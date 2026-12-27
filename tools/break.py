#!/usr/bin/env python3
"""从 check/<卡号> 固定提交取独立复核材料并核验（归 P1-X45）。"""


def is_key_card(card):
    return False


def skip_pure_test(files, commits, card):
    return False


def verify_checkout(manifest, base, head, check_sha):
    return ["not implemented"]


def verify_materials(card, challenges, manifest, min_distinct=2):
    return ["not implemented"]


def verify_outcomes(selected, meta, outcomes, expected_head, expected=None):
    return ["not implemented"]


def build_plan(card, changed_files):
    return {}


def zero_enumeration_errors(record, changed_files, head):
    return ["not implemented"]


if __name__ == "__main__":
    raise SystemExit("not implemented")
