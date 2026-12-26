# The asdf-managed Node every module that shells out to npm agrees on: asdf
# installs it, @larksuite/cli, Pi Roam (which needs 26.15.1 or newer) and the Pi
# extensions are installed with its npm.
# Modules name this version explicitly rather than going through `asdf where
# nodejs` or the shims, which resolve against the cwd's .tool-versions.
{
  nodeVersion = "26.15.1";
}
