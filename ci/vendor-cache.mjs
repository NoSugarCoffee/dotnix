// Forks can read Actions caches. Only the authenticated ciphertext of these
// vendor packages belongs there, never the Nix file cache or its tarball.
import { execFileSync, spawn } from "node:child_process";
import { createCipheriv, createDecipheriv, createHmac, randomBytes } from "node:crypto";
import { once } from "node:events";
import { appendFileSync, createReadStream, createWriteStream, mkdtempSync, renameSync, rmSync } from "node:fs";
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
  const packages = JSON.parse(execFileSync("nix", ["eval", "--json", attr, "--apply",
    "ps: map (p: [ (p.pname or p.name) p.outPath ]) ps"]));
  const paths = packages.filter(([name]) => names.includes(name)).map(([, path]) => path).sort();
  if (paths.length !== names.length) process.exit(0);
  const digest = createHmac("sha256", key).update(JSON.stringify(paths)).digest("hex");
  appendFileSync(process.env.GITHUB_OUTPUT, `key=${linux ? "linux-idea-v2" : "mac-v1"}-${digest}\npaths=${JSON.stringify(paths)}\n`);

  // Overlap signed binary downloads with Actions cache restore. Only output
  // paths are eligible. The full build handles misses and retries as usual.
  const other = packages.map(([, path]) => path).filter(path =>
    path.startsWith("/nix/store/") && !path.endsWith(".drv") && !paths.includes(path));
  if (other.length) {
    spawn("perl", ["-e", "alarm 90; exec @ARGV", "nix-store", "--realise", "--keep-going",
      "--max-jobs", "0", ...other], { detached: true, stdio: "ignore" }).unref();
  }
  process.exit(0);
}

const paths = JSON.parse(process.env.VENDOR_PATHS);
const context = Buffer.from(JSON.stringify(paths));
const temp = mkdtempSync(process.env.RUNNER_TEMP + "/vendor-cache-");
const store = "file://" + temp;
const sealed = temp + ".partial";
try {
  if (mode === "save") {
    execFileSync("nix", ["copy", "--to", store + "?compression=zstd&compression-level=1", ...paths], { stdio: "inherit" });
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
    execFileSync("nix", ["copy", "--from", store, "--no-check-sigs", ...paths], { stdio: "inherit" });
    execFileSync("nix", ["path-info", ...paths], { stdio: "inherit" });
  }
} finally {
  rmSync(temp, { recursive: true, force: true });
  rmSync(sealed, { force: true });
}
