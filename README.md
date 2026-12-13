# Trash Loaf 0.2.3

[Try the interactive demo](https://home-base.tail092134.ts.net/trashloaf/) · [Report an issue](https://github.com/KDreynolds/TrashLoaf/issues)

This release renames the CLI to `trashloaf`. Existing contracts and their pins are unchanged. The report viewer also accepts v1 reports from earlier releases. If you install from the source archive, update your command and use `TRASHLOAF_PIN` in the README example. No PyPI release.

Trash Loaf checks what a patch should change and what must stay the same. QA writes an independent contract. A CLI compares the previous build, the proposed build and an intentionally faulty control.

## Quick start

 Python 3.10+ and its standard library. Tested with Python 3.12 on Linux. From the extracted folder run each command separately.

```sh
python3 demo.py leak
python3 demo.py fixed
python3 demo.py base
python3 -m unittest -v
```

The leak should exit 1 with a Canadian shipping regression. Fixed exits 0. Base exits 1 for a missing change. Each prints a unique evidence directory containing report.json and junit.xml. Open the JSON in the companion website for a local viewer. The CLI alone is sufficient for CI.

## Connect a real service

Start three disposable instances of a read-only price quote endpoint on localhost. Use the last accepted build on port 8101, the candidate on 8102 and an independently maintained faulty variant on 8103. The included adapter POSTs JSON and expects HTTP 200 and one JSON response. For other protocols replace the adapter with a program that reads one JSON input from stdin, writes one normalized JSON observation to stdout and exits zero. Put no logging on stdout. Each invocation is a new process. Reset external state between scenarios. No app startup, builds or fixture resets happen automatically.

Copy demo/contract.json to quotes.json. Replace the examples with independently reviewed cases. Money is in cents in the demo. For every case specify a unique printable id, input, before, after and fault. Identical before and after values require preservation. Different values specify intended change. The fault is a predicted wrong result that must differ from after. In the demo the faulty variant reverses the free shipping decision. Run separate contracts for faults affecting different groups of cases. A control that merely returns a constant offers little evidence.

After reviewing the file, compute its byte digest once with the following command and record the result as TRASHLOAF_PIN in trusted CI configuration.

```sh
python3 -c 'import hashlib;print(hashlib.sha256(open("quotes.json","rb").read()).hexdigest())'
```

Run from the extracted directory with the reviewed file present.

```sh
python3 trashloaf.py quotes.json --pin "$TRASHLOAF_PIN" \
  --before '["python3","http_adapter.py","8101","/quote"]' \
  --after  '["python3","http_adapter.py","8102","/quote"]' \
  --fault  '["python3","http_adapter.py","8103","/quote"]' \
  --repeat 2 --timeout 5 --out evidence
```

The runner compares sorted-key JSON encodings. Object key order is ignored. Arrays retain order, 1 and 1.0 differ, and floating-point precision follows Python. Prefer integer units or strings. Duplicate keys, nonfinite numbers and outputs over 1 MiB fail. The HTTP adapter has a separate four-second socket timeout. Repetition can reveal variability but cannot prove stability. Execution is serial with three roles per case and at least two runs per role. A probe error ends repeats for that role.

## CI boundary

Run the reviewer-controlled CLI and adapters outside the proposed checkout. Keep the pin outside it too. The demo pin lives beside the contract for convenience only. Build and execute untrusted changes in disposable isolated environments without credentials or write access to the runner. The CLI itself provides no sandbox. Child commands inherit the environment, can access files and may consume disk before the output check. Never source commands from candidate metadata. Use synthetic fixtures. Reports contain raw observed and expected outputs. Restrict retention and access.

Require exit 0. Exit 1 means at least one case blocked, including an adapter failure. Exit 2 indicates configuration or runner setup errors. Fail closed on all other exits or missing evidence. Collect only this invocation's artifacts, including on failure. Command hashes identify argument lists, not build contents. Record immutable build identities separately in CI. JSON and JUnit are unsigned. The viewer displays supplied verdicts and uses JavaScript number precision.

## Agent repair instructions

Give the coding agent a sanitized failing case, its input, expected output, observed output and the task statement. Request a minimal implementation change. Keep reviewers responsible for changes to expected behavior, controls and fixtures. Re-run the complete contract and existing suites after each fix. Escalate baseline drift or instability to QA before changing code.

## Installation and development

Run directly with Python. Optional installation in an active virtual environment with `python3 -m pip install .` adds the `trashloaf` command. Keep the extracted source directory for demo fixtures and the HTTP adapter. No package registry release is required.

Run `python3 build_site.py` to regenerate the website, downloads and checksums. Run `python3 -m http.server 8080 --bind 127.0.0.1 --directory public` for a local preview. See DEPLOY.md for deployment and rollback.

## Contributing

Include a failing test and a minimal fixture using synthetic data. Keep the runtime dependency-free. Run the unit tests, site build and `node test_site.js` before submitting changes. Contract changes should explain how the desired behavior changed. Avoid publishing real customer outputs, credentials or private URLs in reports.

Released under the MIT License. See LICENSE.

## For coding agents

Suggested rule for a project that has a reviewed Trash Loaf contract:

> Before marking a behavior fix complete, run the project’s Trash Loaf check and link the report in the PR. Confirm the regression check catches the known-bad build and the patched build meets the contract. Do not change the contract or its pin to make the check pass. If no reviewed contract is configured, report that instead of claiming verification.
