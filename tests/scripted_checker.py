"""A scripted checker for tests: python scripted_checker.py BEHAVIOUR.

A verdict (pass, fail, stale, missing, inconclusive, or any other word) prints
that answer, and adds a line to the file `runs` in the checkout (CHECKOUT), so a
test can count the runs. The other behaviours: other-pass (a pass for another patch),
planted and planted-receipt (a pass and a receipt holding PLANTED),
wrong-digest, garbage, nul and surrogate (a pass whose patch holds U+0000, or a
lone surrogate), crash, hang, flood, environment (prints what the runner gave
it), slow (prints when it ran) and wait (a pass, once the file `release`
appears in the checkout; it writes `started` there first).
Uses the standard library only, because the runner gives it no environment.
"""

import hashlib
import json
import os
import subprocess
import sys
import time

# Markers planted in a patch, test output and a receipt, standing for content a
# log must never hold. They are made up and grant nothing.
PLANTED = [
    "+PLANTED-PATCH-5f1c\n",
    "FAILED test_marker: PLANTED-OUTPUT-9b2e",
    "Receipt for PLANTED-RECEIPT-41d7",
]


def answer(
    verdict: str, digest_of: str | None = None, patch: str = "", summary: str = ""
) -> str:
    patch = patch or f"patch for {verdict}\n"
    digest = hashlib.sha256(
        (digest_of or patch).encode("utf-8", "surrogatepass")
    ).hexdigest()
    return json.dumps(
        {
            "message": "checker_response/v1",
            "verdict": verdict,
            "patch": patch,
            "patch_digest": f"sha256:{digest}",
            "evidence_digest": "sha256:" + "e" * 64,
            "test_summary": summary or f"scripted {verdict}",
        }
    )


def main(behaviour: str) -> None:
    if behaviour == "wrong-digest":
        print(answer("pass", digest_of="another patch"))
    elif behaviour == "other-pass":
        print(answer("pass", patch="another patch\n"))
    elif behaviour == "planted":
        print(answer("pass", patch=PLANTED[0], summary=PLANTED[1]))
    elif behaviour == "planted-receipt":
        print(PLANTED[2])
    elif behaviour == "nul":
        print(answer("pass", patch="patch for pass\x00\n"))
    elif behaviour == "surrogate":
        print(answer("pass", patch="patch for pass \ud800\n"))
    elif behaviour == "garbage":
        print("not a checker response")
    elif behaviour == "crash":
        print(answer("pass"))
        sys.exit(3)
    elif behaviour == "hang":
        # A child that keeps standard output open outlives this process unless
        # the runner kills the whole group. Its PID goes in the checkout.
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        with open(os.path.join(os.environ["CHECKOUT"], "child.pid"), "w") as pid:
            pid.write(str(child.pid))
        time.sleep(60)
    elif behaviour == "flood":
        sys.stdout.write("x" * (5 * 1024 * 1024))
    elif behaviour == "environment":
        tmp = os.environ.get("TMPDIR", "")
        print(
            json.dumps(
                {
                    "environment": dict(os.environ),
                    "cwd": os.getcwd(),
                    "tmp_entries": os.listdir(tmp) if tmp else None,
                }
            )
        )
    elif behaviour == "wait":
        checkout = os.environ["CHECKOUT"]
        open(os.path.join(checkout, "started"), "w").close()
        for _ in range(1000):
            if os.path.exists(os.path.join(checkout, "release")):
                break
            time.sleep(0.01)
        print(answer("pass"))
    elif behaviour == "slow":
        start = time.monotonic()
        time.sleep(0.5)
        print(json.dumps({"start": start, "end": time.monotonic()}))
    else:
        with open(os.path.join(os.environ["CHECKOUT"], "runs"), "a") as runs:
            runs.write(f"{behaviour}\n")
        print(answer(behaviour))


if __name__ == "__main__":
    main(sys.argv[1])
