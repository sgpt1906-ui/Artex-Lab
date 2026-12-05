# ARTEX lab repository bootstrap

Minimal harmless preflight only. No samples, credentials or evidence are included.

Unzip this archive locally. Upload the extracted `.github` and `scripts` folders
and this README to the root of `sgpt1906-ui/Artex-Lab`, using its main branch.
Do NOT upload the ZIP itself expecting GitHub to extract it. Keep folder paths intact.

The workflow accepts only an opaque UUID4 and a Windows/Android preflight profile.
The controller stores the repository-scoped PAT; this worker repository needs no PAT.
No arbitrary file execution, live guest access or Drive credentials are enabled here.

After initialization, the controller can test actual dispatch permission with a
harmless run. Public workflow inputs/logs must never contain private sample data.
