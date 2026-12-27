#!/usr/bin/env python3
"""独立核账空壳（红提交）。"""

import sys


def audit_clean_sample_is_all_zero():
    raise AssertionError("audit not implemented")


def audit_catches_every_planted_case():
    raise AssertionError("audit not implemented")


def audit_uses_no_product_code():
    raise AssertionError("audit not implemented")


def selftest():
    audit_clean_sample_is_all_zero()
    audit_catches_every_planted_case()
    audit_uses_no_product_code()
    return 0


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    if "--selftest" in argv:
        return selftest()
    return 0


if __name__ == "__main__":
    sys.exit(main())
