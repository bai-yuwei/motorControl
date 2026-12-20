"""Recheck KiCad outputs and the saved engineering-sample package."""
from build_release import checks, verify

if __name__=='__main__':
    checks()
    verify()
