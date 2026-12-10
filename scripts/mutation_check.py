"""Proves that the tests really guard the safety rules.

For each rule it temporarily breaks the code, runs the tests that are meant to protect that rule, and expects them to FAIL.
The original file is always restored. Exit code 1 if any broken rule goes unnoticed by the tests.

    python scripts/mutation_check.py            # all rules
    python scripts/mutation_check.py hotspot    # only rules whose name contains "hotspot"
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# (rule, file, original text, broken text, tests that must notice)
MUTATIONS = [
    ("a sensitive complaint always goes to a person", "agents/policy.py", "    human = sensitive or (not auto_ok) or low_conf\n    if sensitive:\n        auto_ok = False",
     "    human = (not auto_ok) or low_conf", "tests/test_policy.py tests/test_guards.py tests/test_eval_safety.py"),
    ("confidential complaints accept no photos", "agents/photos.py", "    if g.identity_hiding:\n        raise PhotoError", "    if False:\n        raise PhotoError",
     "tests/test_photos.py"),
    ("a citizen never sees the model internals of a photo check", "agents/photos.py", "    if v and staff:  # the AI's opinion", "    if v:  # the AI's opinion",
     "tests/test_photos.py tests/test_v3_api.py"),
    ("hotspot map leaves out confidential complaints", "api/views_v3.py", "        qs = qs.filter(identity_hiding=False)\n", "        qs = qs\n",
     "tests/test_v3_api.py"),
    ("public figures hide groups smaller than five", "api/views_v3.py", "MIN_GROUP = 5", "MIN_GROUP = 1", "tests/test_v3_api.py"),
    ("CSV export neutralises spreadsheet formulas", "api/views_v3.py", "if s[:1] in {\"=\", \"+\", \"-\", \"@\", \"\\t\", \"\\r\"} else s", "if False else s",
     "tests/test_v3_api.py"),
    ("feedback can be given only once", "api/views_v3.py", "        if g.feedback_rating is not None:", "        if False:", "tests/test_v3_api.py"),
    ("staff accounts cannot self-delete", "api/views_v3.py", "if user.is_superuser or (p and p.is_staff_role):", "if False:", "tests/test_v3_api.py"),
    ("erasing an account removes contact details", "agents/privacy.py", "            setattr(g, f, \"\")\n        g.consent_to_contact = False\n        g.citizen = None",
     "            pass\n        g.consent_to_contact = False\n        g.citizen = None", "tests/test_v3_api.py tests/test_privacy.py"),
    ("internal notes are for staff only", "api/views_v3.py", "class GrievanceNotes(Officer):", "class GrievanceNotes(Public):", "tests/test_v3_api.py"),
    ("the hotspot map is for staff only", "api/views_v3.py", "class Hotspots(Officer):", "class Hotspots(Public):", "tests/test_v3_api.py"),
    ("CSV export is for staff only", "api/views_v3.py", "class ExportCsv(Officer):", "class ExportCsv(Public):", "tests/test_v3_api.py"),
    ("the same photo cannot be added twice", "agents/photos.py", "if g.attachments.filter(kind=kind, sha256=proc.sha256).exists():", "if False:", "tests/test_photos.py"),
    ("a report saved late cannot undo its incident group", "grievances/models.py", "and f.name != \"group\"]", "and False]", "tests/test_grouping.py"),
    ("two groups started for one incident are merged", "agents/grouping.py", "            _merge(drop, keep)\n", "            pass\n", "tests/test_grouping.py"),
    ("joining repeats the duplicate search under the lock", "agents/grouping.py", "            match, similarity = find_match(g)  # a report", "            match, similarity = None, 0.0  # a report", "tests/test_grouping.py"),
    # ---- version 4: accounts, two experiences, privacy of the person who filed ----
    ("a wrong one-time code counts towards the five-attempt limit", "accounts/otp.py", "        elif ch.attempts >= MAX_ATTEMPTS:", "        elif False:",
     "tests/test_v4_access.py"),
    ("only the owner can follow a complaint", "api/permissions.py", "    if not g.citizen_id:\n        return True\n    user = request.user\n    return bool(",
     "    return True\n    user = request.user\n    return bool(", "tests/test_v4_access.py"),
    ("staff cannot file complaints", "api/permissions.py", "        if access.profile and access.profile.is_staff_role:\n            return \"err.citizens_only\", 403",
     "        if False:\n            return \"err.citizens_only\", 403", "tests/test_v4_access.py"),
    ("visitors cannot file when anonymous filing is off", "api/permissions.py", "    return \"err.sign_in_needed\", 401", "    return None", "tests/test_v4_access.py"),
    ("a citizen cannot open the officer pages", "accounts/access.py", "            if not (p and p.is_staff_role) or (wide and not p.sees_all_departments):",
     "            if wide and not p.sees_all_departments:", "tests/test_v4_access.py"),
    ("the AI activity log is for supervisors only", "api/views.py", "class Traces(Supervisor):", "class Traces(Officer):", "tests/test_v4_access.py"),
    ("a contact reveal is written to the audit log", "api/views.py", "actions.audit(action=\"contact_revealed\"", "(lambda **k: None)(action=\"contact_revealed\"",
     "tests/test_v4_access.py"),
    ("a confidential complaint's contact can never be revealed", "api/views.py", "        if g.identity_hiding:\n            return refuse(request, \"err.reveal_protected\"", "        if False:\n            return refuse(request, \"err.reveal_protected\"",
     "tests/test_v4_access.py"),
    ("the citizen never sees where a photo came from", "agents/photos.py", "    if staff and att.provenance:", "    if att.provenance:", "tests/test_v4_access.py"),
]


def run_tests(targets: str) -> bool:
    r = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", "-W", "ignore", *targets.split()],
                       cwd=ROOT, capture_output=True, text=True)
    return r.returncode == 0


def main():
    only = sys.argv[1].lower() if len(sys.argv) > 1 else ""
    missed, ran = [], 0
    for rule, rel, old, new, targets in MUTATIONS:
        if only and only not in rule.lower():
            continue
        path = ROOT / rel
        original = path.read_text()
        if original.count(old) != 1:
            print(f"SKIP   {rule}  (pattern appears {original.count(old)} times in {rel}; update the script)")
            missed.append(rule)
            continue
        ran += 1
        try:
            path.write_text(original.replace(old, new))
            survived = run_tests(targets)
        finally:
            path.write_text(original)
        print(("MISSED " if survived else "caught ") + rule)
        if survived:
            missed.append(rule)
    print(f"\n{ran - len([m for m in missed])} of {ran} broken rules were caught by the tests." if not missed else f"\nNOT CAUGHT: {missed}")
    sys.exit(1 if missed else 0)


if __name__ == "__main__":
    main()
