// Forks can read Actions caches. Only the authenticated ciphertext of these
// vendor packages belongs there, never the Nix file cache or its tarball.
import { execFileSync, spawn } from "node:child_process";
import { createCipheriv, createDecipheriv, createHmac, randomBytes } from "node:crypto";
import { once } from "node:events";
import { appendFileSync, createReadStream, createWriteStream, mkdtempSync, renameSync, rmSync, writeFileSync } from "node:fs";
import { open } from "node:fs/promises";
import { pipeline } from "node:stream/promises";

const secret = process.env.DOTNIX_BUILD_CACHE_KEY;
delete process.env.DOTNIX_BUILD_CACHE_KEY;
if (!/^[0-9a-f]{64}$/i.test(secret)) process.exit(0);
const key = Buffer.from(secret, "hex");
const [mode, attr] = process.argv.slice(2);
const linux = process.env.RUNNER_OS === "Linux";
const archive = process.env.RUNNER_TEMP + "/mac-packages.enc";

if (mode === "key") {
  const names = linux ? ["idea"] : ["android-sdk-cmdline-tools", "idea", "cursor", "google-chrome"];
  const packages = execFileSync("nix", ["eval", "--json", attr, "--apply", `ps:
    map (p: p.outPath) (builtins.filter
      (p: builtins.elem (p.pname or p.name) [ ${names.map(name => JSON.stringify(name)).join(" ")} ]) ps)`]);
  const paths = JSON.parse(packages).sort();
  if (paths.length !== names.length) process.exit(0);
  const digest = createHmac("sha256", key).update(JSON.stringify(paths)).digest("hex");
  appendFileSync(process.env.GITHUB_OUTPUT, `key=${linux ? "linux-idea" : "mac"}-v1-${digest}\npaths=${JSON.stringify(paths)}\n`);
  process.exit(0);
}

// IDEA on Linux references a large runtime closure already on upstream
// caches. Keep only the IDE's NAR and let Nix resolve its references.
function saveIdea(path, dir) {
  const id = path.split("/").pop().split("-")[0];
  const query = flag => execFileSync("nix-store", ["--query", flag, path], { encoding: "utf8" }).trim();
  const refs = query("--references").replaceAll("/nix/store/", "").split("\n");
  const file = id + ".nar.zst";
  execFileSync("bash", ["-o", "pipefail", "-c", 'nix store dump-path "$1" | zstd -q -1 -T2 -o "$2"', "cache", path, dir + "/" + file]);
  writeFileSync(dir + "/nix-cache-info", "StoreDir: /nix/store\n");
  writeFileSync(dir + "/" + id + ".narinfo", [
    "StorePath: " + path,
    "URL: " + file,
    "Compression: zstd",
    "NarHash: " + query("--hash"),
    "NarSize: " + query("--size"),
    "References: " + refs.join(" "),
    "",
  ].join("\n"));
}

const paths = JSON.parse(process.env.VENDOR_PATHS);
const context = Buffer.from(JSON.stringify(paths));
const temp = mkdtempSync(process.env.RUNNER_TEMP + "/vendor-cache-");
const store = "file://" + temp;
const sealed = temp + ".partial";
let restored = false;
try {
  if (mode === "save") {
    if (linux) {
      saveIdea(paths[0], temp);
    } else {
      execFileSync("nix", ["copy", "--to", store + "?compression=zstd&compression-level=1", ...paths], { stdio: "inherit" });
    }
    const nonce = randomBytes(12);
    const cipher = createCipheriv("aes-256-gcm", key, nonce).setAAD(context);
    const tar = spawn("tar", ["-C", temp, "-cf", "-", "."], { stdio: ["ignore", "pipe", "inherit"] });
    const [status] = await Promise.all([
      once(tar, "close"),
      pipeline(tar.stdout, cipher, createWriteStream(sealed, { flags: "wx" })),
    ]);
    if (status[0] !== 0) throw new Error("tar failed");
    appendFileSync(sealed, Buffer.concat([nonce, cipher.getAuthTag()]));
    renameSync(sealed, archive);
  } else if (mode === "restore") {
    // Do not extract anything until GCM has verified the entire archive.
    const input = await open(archive, "r");
    const end = (await input.stat()).size - 28;
    const trailer = Buffer.alloc(28);
    await input.read(trailer, 0, trailer.length, end);
    await input.close();
    const cipher = createDecipheriv("aes-256-gcm", key, trailer.subarray(0, 12));
    cipher.setAuthTag(trailer.subarray(12)).setAAD(context);
    const tar = temp + "/cache.tar";
    await pipeline(createReadStream(archive, { end: end - 1 }), cipher, createWriteStream(tar));
    execFileSync("tar", ["-C", temp, "-xf", tar]);
    rmSync(tar);
    appendFileSync(process.env.GITHUB_OUTPUT, `store=${store}?priority=1&trusted=1\n`);
    restored = true;
  }
} finally {
  if (!restored) rmSync(temp, { recursive: true, force: true });
  rmSync(sealed, { force: true });
}
