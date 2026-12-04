---
name: linux-kernel-runtime-livepatch
description: Inspect and develop runtime patches for a running Linux kernel using a memory dump, BTF, Ghidra, and a loadable module. Use for source- or header-free kernel reverse engineering, runtime patch feasibility, or troubleshooting this toolkit; distinguish this approach from the kernel livepatch framework.
---

# Linux kernel runtime patching

These helpers snapshot a running kernel and reconstruct types and addresses for a custom module. They do not implement the Linux livepatch framework. Prefer a supported vendor or kernel livepatch workflow when it meets the request.

## Scope and prerequisites

- Identify the target host, kernel release, architecture, requested behavior, and whether the user wants analysis, a module, or deployment. Do not load a module or modify a running kernel without authorization for that target.
- Kernel memory and symbols can expose sensitive data. Store dumps in a restricted directory on the target or an authorized analysis host; do not share them without authorization. A dump is not an atomic snapshot.
- The dump helper needs privileged access to `/proc/kcore` and unmasked `/proc/kallsyms`, plus `/sys/kernel/btf/vmlinux`. It supports x86-64 and AArch64 and expects particular kernel module BTF layouts; it can fail on other kernels or under lockdown. Check errors and stop rather than treating a partial dump as complete.
- The Ghidra helpers require a local Ghidra installation (`GHIDRA_HOME` or `--ghidra`) or the `org.ghidra_sre.Ghidra` Flatpak. Python 3 is required. The example build requires GCC and make; module loading may also be restricted by kernel configuration, signing, or lockdown.
- Generated function addresses and module layouts belong to the captured boot and target. Refresh the dump after reboot or relevant module changes; do not reuse addresses across hosts. Verify the target and boot identity before deployment.

## Workflow

Run the commands from a private working directory. Set `SKILL_DIR` to the absolute path of this skill directory. Use a dedicated test machine or VM first; prepare a recovery path because a bad module can crash or corrupt the kernel.

1. Capture the target's kernel release, boot ID, architecture, and loaded modules. Run the dump on the target with authorized privileges:

   ```bash
   python3 "$SKILL_DIR/kdump_sections.py" ./kdump
   ```

   Check that the command succeeds, `kdump/manifest.json` exists, needed sections and symbols are present, and addresses are nonzero. Record the capture identity alongside the dump. The manifest stores absolute paths; keep its files at those paths or update the manifest if moved.

2. Import and inspect as an unprivileged user (adjust ownership or access to the private dump if necessary):

   ```bash
   python3 "$SKILL_DIR/ghidra_load.py" ./kdump/manifest.json ./ghidra kernel
   python3 "$SKILL_DIR/ghidra_print_func.py" FUNCTION ./ghidra kernel
   ```

   Search `kdump/kallsyms` for candidates. Ghidra analysis is disabled by default; pass `--analyze` to the import for full analysis, which can take a long time. For a raw range, use `ghidra_print_func.py ADDRESS ./ghidra kernel --disasm LENGTH`. Use `read_kdump.py ./kdump/manifest.json ADDRESS LENGTH -x` to inspect captured bytes. Treat decompilation as a hypothesis and confirm relevant instructions and calling conventions.

3. Generate types and function pointers for this snapshot:

   ```bash
   python3 "$SKILL_DIR/gen_vmlinux_h.py" ./kdump/manifest.json ./vmlinux.h
   ```

   Check the generated declarations against BTF and disassembly. Not every symbol has BTF information; a name in kallsyms does not guarantee a usable declaration or safe calling convention. Addresses may become stale if modules change.

4. Design the smallest patch that meets the request. Assess concurrency, instruction boundaries, architecture, function lifetime, and rollback; document assumptions and unsupported cases. The bundled `example-module/` demonstrates a minimal module build and requires the generated `vmlinux.h` in its build directory; it is not a validated patching or rollback framework. Do not assume `text_poke()` or kprobes are available or safe for a particular target.

5. Build and test against the exact target configuration in a disposable environment. Verify module compatibility and behavior, including failure handling and unload/rollback. Report the artifact, target identity, tests, limitations, and recovery procedure. Deploy only when authorized; check boot identity and module state again immediately before loading, then verify behavior and logs.

Upstream: https://github.com/DavidBuchanan314/kernel-livepatch-skill, commit `0ac94b69f1533f326073b8b287982715116a4bcd`. See [LICENSE](LICENSE).
