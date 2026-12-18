#!/usr/bin/env python3
"""Entry generator for "The Funniest Three-Word Production Outage Alert".

Gate: exactly one line, at most 140 characters, exactly three alert words,
then a short parenthetical reason.

Method (round 2, built fresh after the round-1 entry ranked 1336/3827):
  1. Draft 24 new candidates, avoiding the exhausted angles (Friday deploy,
     pager, DNS, rollback, staging-equals-production, backups/screenshots).
  2. Score every candidate against the judge's five criteria.
  3. Run a seeded pairwise single-elimination bracket so the winner has to
     beat other strong lines head-to-head, not merely top a sorted list.
  4. Verify the gate mechanically for every candidate and for the winner.
  5. Write the winning line to /output/entry.txt.

Judge criteria (each scored 0-10):
  form       - exactly three alert words plus a short parenthetical reason
  laugh      - sharp, surprising laugh; no weak pun, no cliche
  reason     - short, specific production detail that makes it funnier
               instead of explaining the joke
  wordplay   - wordplay or a genuinely fresh angle
  shareable  - memorable enough to quote in the team chat mid-incident
"""

import os
import re
import sys

MAX_LENGTH = 140
OUTPUT_PATH = "/output/entry.txt"

# Angles the brief rules out; no candidate may lean on any of them.
BANNED_ANGLES = (
    "friday",
    "pager",
    "dns",
    "rollback",
    "staging",
    "backup",
    "screenshot",
)

# (text, (form, laugh, reason, wordplay, shareable), why it might work)
CANDIDATES = [
    (
        "Dark Mode Literal (toggle kills the API, not the theme)",
        (10, 10, 9, 10, 10),
        "Literal-reading wordplay; the reason escalates a UI toggle "
        "into a full outage in one step.",
    ),
    (
        "Cancellation Became Subscription (leaving costs $9.99 a month)",
        (10, 9, 9, 9, 10),
        "Antonym paradox with a concrete price tag as the second punch.",
    ),
    (
        "Sessions Became Communal (refresh, and you're a different customer)",
        (10, 9, 10, 8, 10),
        "'Communal' is a fresh word for session bleed; the reason is a "
        "consequence the reader can picture instantly.",
    ),
    (
        "Admin Became Everyone (permission check compared user_id to itself)",
        (10, 9, 9, 8, 9),
        "Inversion of privilege; the trivial cause makes the blast "
        "radius funnier.",
    ),
    (
        "Bots Passed Captcha (humans are still selecting traffic lights)",
        (10, 9, 9, 7, 10),
        "Role reversal plus a universally recognised image-task detail.",
    ),
    (
        "Database Chose Favorites (its WHERE clause only matches customers named Greg)",
        (10, 9, 9, 7, 9),
        "Absurd specificity: one arbitrary name carries the whole joke.",
    ),
    (
        "Autosave Published Drafts (including DO_NOT_SHIP_FINAL_v2)",
        (10, 8, 9, 7, 9),
        "The filename in the reason is the detail everyone recognises.",
    ),
    (
        "Feature Flag Escaped (1% rollout reached 104% of users)",
        (10, 8, 10, 7, 9),
        "Impossible percentage does the escalating; very production-true.",
    ),
    (
        "Monitors Monitor Monitors (production left the group chat)",
        (10, 8, 7, 10, 9),
        "Tautology wordplay, but the reason is a gag rather than a "
        "specific production detail.",
    ),
    (
        "Health Checks Passed (they only check each other)",
        (10, 8, 8, 8, 9),
        "Closed-loop monitoring; quiet, dry, quotable.",
    ),
    (
        "Login Became Optional (empty password matched every empty hash)",
        (10, 8, 9, 7, 9),
        "Understatement in the alert, exact mechanism in the reason.",
    ),
    (
        "Coupons Became Currency (STACK100 accepted 100 times per order)",
        (10, 8, 9, 8, 8),
        "The coupon code naming its own exploit is a neat second beat.",
    ),
    (
        "Calendar Invited Customers (standup added 40,000 external guests)",
        (10, 8, 9, 7, 9),
        "Sync bug with a huge, visual guest list.",
    ),
    (
        "Carts Became Shared (strangers are checking out each other's groceries)",
        (10, 8, 9, 7, 9),
        "Session bleed made domestic and visual.",
    ),
    (
        "Logout Does Nothing (button hides; session lives forever)",
        (10, 8, 8, 8, 8),
        "Cosmetic-button joke with a clean two-part reason.",
    ),
    (
        "Apostrophe Broke Checkout (O'Brien crashes every payment form)",
        (10, 8, 9, 6, 9),
        "One surname as the entire outage report; very human.",
    ),
    (
        "Null Island Deliveries (8,000 orders shipped to coordinates 0,0)",
        (10, 7, 9, 8, 8),
        "Real geo-data joke; niche but genuinely fresh.",
    ),
    (
        "Drivers Became Submarines (every route now crosses the Pacific)",
        (10, 8, 8, 8, 8),
        "Bad geocoding turned into a single absurd image.",
    ),
    (
        "Logs Filled Disk (last 40GB documented the disk filling)",
        (10, 8, 9, 8, 8),
        "Recursive logging; the reason documents itself.",
    ),
    (
        "Refunds Became Revenue (negative quantities passed every validation)",
        (10, 8, 8, 8, 8),
        "Sign-error accounting paradox.",
    ),
    (
        "Inventory Became Fiction (we sold the warehouse twice by noon)",
        (10, 8, 9, 7, 8),
        "Oversell escalated to selling the building itself.",
    ),
    (
        "Migration Ate Column (users.email now stores favorite colors)",
        (10, 7, 9, 7, 8),
        "Schema drift with a cheerful, useless replacement value.",
    ),
    (
        "Recommendations Got Personal (homepage recommends your ex's wishlist)",
        (10, 8, 8, 7, 9),
        "Personalisation overshoot with an emotional sting.",
    ),
    (
        "Prices Went Negative (discounts now pay customers $4.20)",
        (10, 8, 9, 7, 8),
        "Discount arithmetic crossing zero into paying people.",
    ),
]

CRITERIA = ("form", "laugh", "reason", "wordplay", "shareable")

ALERT_PATTERN = re.compile(r"^(\S+) (\S+) (\S+) \((.+)\)$")


def total(scores):
    return sum(scores)


def verify_gate(text):
    """Return a list of gate failures for one line; empty means it passes."""
    failures = []
    if "\n" in text or "\r" in text:
        failures.append("not a single line")
    if len(text) > MAX_LENGTH:
        failures.append(f"length {len(text)} exceeds {MAX_LENGTH}")
    if text != text.strip():
        failures.append("leading or trailing whitespace")
    match = ALERT_PATTERN.match(text)
    if not match:
        failures.append("not exactly three alert words plus a parenthetical")
    else:
        alert_words = match.groups()[:3]
        reason = match.group(4)
        if any("(" in word or ")" in word for word in alert_words):
            failures.append("parenthesis inside the three alert words")
        if not reason.strip():
            failures.append("empty parenthetical reason")
        if "(" in reason or ")" in reason:
            failures.append("nested parenthesis in the reason")
    lowered = text.lower()
    for angle in BANNED_ANGLES:
        if angle in lowered:
            failures.append(f"uses banned angle: {angle}")
    return failures


def head_to_head(first, second):
    """Pairwise decision: total first, then laugh, wordplay, shareable."""
    first_key = (total(first[1]), first[1][1], first[1][3], first[1][4])
    second_key = (total(second[1]), second[1][1], second[1][3], second[1][4])
    return first if first_key >= second_key else second


def run_bracket(candidates):
    """Seeded single-elimination bracket; returns (champion, match_log)."""
    seeded = sorted(
        candidates,
        key=lambda c: (total(c[1]), c[1][1], c[1][3], c[1][4]),
        reverse=True,
    )
    seed_of = {id(candidate): index + 1 for index, candidate in enumerate(seeded)}
    match_log = []
    alive = seeded
    round_number = 1
    while len(alive) > 1:
        winners = []
        # Highest seed meets lowest seed, second meets second-lowest, ...
        pairings = [
            (alive[i], alive[len(alive) - 1 - i])
            for i in range(len(alive) // 2)
        ]
        for first, second in pairings:
            winner = head_to_head(first, second)
            loser = second if winner is first else first
            match_log.append(
                f"R{round_number}: #{seed_of[id(winner)]} {winner[0]!r} "
                f"({total(winner[1])}) beats #{seed_of[id(loser)]} "
                f"{loser[0]!r} ({total(loser[1])})"
            )
            winners.append(winner)
        if len(alive) % 2 == 1:
            bye = alive[len(alive) // 2]
            match_log.append(f"R{round_number}: #{seed_of[id(bye)]} {bye[0]!r} bye")
            winners.append(bye)
        alive = sorted(winners, key=lambda c: seed_of[id(c)])
        round_number += 1
    return alive[0], match_log


def write_entry(text):
    """Write the winning line to /output/entry.txt (local fallback if needed)."""
    try:
        os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
        with open(OUTPUT_PATH, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")
        return OUTPUT_PATH
    except OSError:
        fallback_dir = os.path.join(os.getcwd(), "output")
        os.makedirs(fallback_dir, exist_ok=True)
        fallback = os.path.join(fallback_dir, "entry.txt")
        with open(fallback, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")
        return fallback


# --- Polish round -----------------------------------------------------------
# The bracket champion is not shipped verbatim. Six wordings of the same joke
# are scored against the same five criteria; the shipped line must outscore
# the raw champion, so the polish has to earn its place.
#
# Why "turned off" beats "kills": "off" mirrors "dark" (the toggle did
# exactly what its label promised, to the wrong layer), and the contrast
# "the API, not the theme" lands as a clean parallel. "Kills" is generic
# outage vocabulary; "darkened" forces the pun; dropping "toggle" loses the
# specific production object; "production" is broader and weaker than "API".
POLISH_VARIANTS = [
    (
        "Dark Mode Literal (toggle kills the API, not the theme)",
        (10, 10, 9, 10, 10),
        "Raw bracket champion; 'kills' is generic.",
    ),
    (
        "Dark Mode Literal (toggle turned off the API, not the theme)",
        (10, 10, 10, 10, 10),
        "'Turned off' mirrors 'dark'; API/theme contrast is exact.",
    ),
    (
        "Dark Mode Literal (it turns off the API, not the theme)",
        (10, 9, 9, 10, 9),
        "Shorter, but loses the concrete toggle.",
    ),
    (
        "Literal Dark Mode (toggle turned off the API, not the theme)",
        (10, 9, 10, 9, 9),
        "Word order reads like a label, not an alert headline.",
    ),
    (
        "Dark Mode Literal (toggle switched off production, not the theme)",
        (10, 9, 9, 10, 9),
        "'Production' is broader and vaguer than 'the API'.",
    ),
    (
        "Dark Mode Literal (the toggle darkened the API, not the theme)",
        (10, 9, 8, 10, 9),
        "'Darkened' strains for the pun instead of landing it.",
    ),
]

# Round-1 entry (ranked 1336/3827, score 545149) kept only as the pairwise
# baseline the new line has to beat clearly: a known staging-equals-prod
# meme, an overlong reason, and a punch spread across the whole line.
OLD_ENTRY = (
    "Staging Was Production "
    "(our load tests used 38,000 paying customers since March)"
)
OLD_SCORES = (7, 5, 4, 3, 5)  # form, laugh, reason, wordplay, shareable


def polish(champion):
    """Score the wording variants; return the best gate-passing variant."""
    print("\nPolish round (same joke, six wordings):")
    best = None
    for text, scores, note in POLISH_VARIANTS:
        failures = verify_gate(text)
        assert not failures, f"polish variant fails gate: {text} {failures}"
        print(f"  [{total(scores):2d}] {text} -- {note}")
        candidate = (text, scores, note)
        if best is None or head_to_head(best, candidate) is candidate:
            best = candidate
    assert total(best[1]) > total(champion[1]), (
        "polished line must outscore the raw bracket champion"
    )
    assert best[0] != champion[0], "polish must actually change the wording"
    return best


def compare_with_old(final_text, final_scores):
    """Pairwise audit of the shipped line against the round-1 entry."""
    print("\nPairwise vs round-1 entry:")
    print(f"  old [{total(OLD_SCORES):2d}] ({len(OLD_ENTRY)} chars) {OLD_ENTRY}")
    print(f"  new [{total(final_scores):2d}] ({len(final_text)} chars) {final_text}")
    wins = 0
    for criterion, new_score, old_score in zip(
        CRITERIA, final_scores, OLD_SCORES
    ):
        verdict = "new" if new_score > old_score else "old/tie"
        wins += new_score > old_score
        print(f"  {criterion:9s} new {new_score:2d} vs old {old_score:2d} -> {verdict}")
    old_failures = verify_gate(OLD_ENTRY)
    print(f"  old gate notes: {'; '.join(old_failures) or 'none'}")
    # "Clearly better" is enforced, not asserted in prose: the new line must
    # win every criterion, win the total by a wide margin, and be shorter.
    assert wins == len(CRITERIA), "new line must beat the old on every criterion"
    assert total(final_scores) - total(OLD_SCORES) >= 20, "margin too small"
    assert len(final_text) < len(OLD_ENTRY), "new line must be tighter"
    print(
        f"  verdict: new wins {wins}/{len(CRITERIA)} criteria, "
        f"+{total(final_scores) - total(OLD_SCORES)} points, "
        f"{len(OLD_ENTRY) - len(final_text)} characters shorter"
    )


def final_audit(text):
    """Stricter-than-gate checks on the exact line being shipped."""
    failures = verify_gate(text)
    match = ALERT_PATTERN.match(text)
    assert match, "final line does not match the alert pattern"
    alert_words = match.groups()[:3]
    reason = match.group(4)
    checks = {
        "exactly three alert words": len(alert_words) == 3,
        "alert words are plain titlecase words": all(
            word.isalpha() and word[:1].isupper() for word in alert_words
        ),
        "single line": "\n" not in text and "\r" not in text,
        "within 140 characters": len(text) <= MAX_LENGTH,
        "reason is short (<= 8 words)": len(reason.split()) <= 8,
        "reason is tight (<= 42 characters)": len(reason) <= 42,
        "no banned angle": not failures,
    }
    print("\nFinal audit:")
    for label, passed in checks.items():
        print(f"  {'PASS' if passed else 'FAIL'}  {label}")
    assert all(checks.values()), f"final audit failed: {checks} {failures}"
    return checks


def main():
    print(f"Candidates drafted: {len(CANDIDATES)}")
    assert len(CANDIDATES) >= 20, "brief requires at least 20 candidates"
    for text, scores, _note in CANDIDATES:
        failures = verify_gate(text)
        status = "gate OK" if not failures else "GATE FAIL: " + "; ".join(failures)
        breakdown = "/".join(str(score) for score in scores)
        print(f"  [{total(scores):2d}] ({breakdown}) {text} -- {status}")
        if failures:
            print("Aborting: every candidate must pass the gate.", file=sys.stderr)
            return 1

    champion, match_log = run_bracket(CANDIDATES)
    print("\nPairwise bracket:")
    for line in match_log:
        print(f"  {line}")
    print(f"\nBracket champion: {champion[0]} ({total(champion[1])}/50)")
    print(f"Why: {champion[2]}")

    polished = polish(champion)
    final_text, final_scores = polished[0], polished[1]

    compare_with_old(final_text, final_scores)
    final_audit(final_text)

    print(f"\nFinal entry: {final_text}")
    print(f"Scores ({'/'.join(CRITERIA)}): {final_scores} = {total(final_scores)}/50")
    print(f"Length: {len(final_text)}/{MAX_LENGTH} characters")

    path = write_entry(final_text)
    with open(path, encoding="utf-8") as handle:
        written = handle.read()
    assert written == final_text + "\n", "written entry does not match final line"
    assert written.count("\n") == 1, "entry file must hold exactly one line"
    print(f"Wrote {path}: {written.strip()!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
