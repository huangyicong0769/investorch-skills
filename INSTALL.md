# Install InvestOrch in local Codex

When asked to install or migrate InvestOrch, run the steps for the user in the intended local Codex profile. Use the host's normal approval flow. A request to inspect an installation is read-only. This installs four Skills. Leave Core, investment data, credentials and approval settings alone.

## Check the destination

```sh
codex --version
codex plugin marketplace list --json
git ls-remote --exit-code https://github.com/huangyicong0769/investorch-skills.git refs/heads/codex-marketplace
```

Use the release branch `codex-marketplace`. If it is unavailable, preserve the current installation. Report the blocker or offer the [local ZIP](README.md#offline-installation). Never substitute a development branch.

If `investorch-skills` exists, inspect `codex plugin list --available --marketplace investorch-skills --json`. Check `marketplaceSource.sourceType`, repository and ref. If the CLI omits the ref, read only `marketplaces.investorch-skills.ref` in the active Codex configuration. Do not print or edit the whole config.

- **Already tracking the release branch** · Keep the registration. To update now, run `codex plugin marketplace upgrade investorch-skills --json` and check that `errors` is empty. Install only if missing or explicitly requested to enable. Verify below.
- **Moving from a local ZIP** · Use the migration steps below for a requested switch to automatic updates. Keep a pinned installation pinned unless asked to switch.
- **Name conflict** · Stop before removal if the source belongs to another project, contains other plugins, or has local edits that would be lost.

## Register and install

For a new source run the following commands in order, checking each result. The listing must show the intended Git marketplace and exactly one matching plugin, `investorch@investorch-skills`.

```sh
codex plugin marketplace add https://github.com/huangyicong0769/investorch-skills.git --ref codex-marketplace
codex plugin list --available --marketplace investorch-skills --json
codex plugin add investorch@investorch-skills
```

## Migrate an existing folder

1. Record the current source path and plugin status. Check the dedicated folder and installed copy for local edits. Leave the original folder in place.
2. Before removing anything, try the registration and installation above with a fresh temporary `CODEX_HOME`. Verify the new source and version there. Only this rehearsal uses the disposable profile. No login is needed.
3. In the intended profile remove the existing plugin if installed, then remove its dedicated registration.

```sh
codex plugin remove investorch@investorch-skills
codex plugin marketplace remove investorch-skills
```

4. Register and install the Git source as above. If the switch fails, inspect the resulting state, remove only the new registration and plugin created during this attempt, then re-add the recorded local path and restore the original plugin status. Never delete the old source folder.

## Verify

```sh
codex plugin marketplace list --json
codex plugin list --marketplace investorch-skills --json
```

Confirm the Git URL and release branch, one installed `investorch@investorch-skills`, its version and `enabled=true`. Use the marketplace source field here. The plugin's own `source` can be a local path inside the Git checkout. Check that a fresh Codex session discovers `investorch`, `investorch-portfolio`, `rqalpha-strategy` and `qmt-strategy` from this plugin when session discovery is available. Report the installed version and any unverified checks.

Codex can refresh the Git marketplace when its app server starts. Open a new conversation for updated Skills. If the desktop was already open, restart it when convenient or ask the agent to refresh this marketplace now. The ZIP option stays on its local copy.
