"""Check that per-locale runtime translation dictionaries are complete and healthy.

Usage:  python scripts/check_i18n.py
Exit code 1 on failure - suitable for CI.
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONT = ROOT / 'frontend'

MENU_LABELS = [
    'Dashboard', 'Students', 'Groups', 'Calendar', 'Courses / Series',
    'Weekly Tests', 'Resources', 'Messages', 'Progress', 'Settings',
    'Tests & Results', 'Courses & Resources', 'Child Progress', 'Account',
    'Home', 'My Lessons', 'My Courses', 'My Tests', 'My Homework',
    'My Videos', 'My Resources', 'Profile',
]

COMMON_LABELS = MENU_LABELS + [
    'Log out', 'Alerts', 'Notifications', 'Mark all read',
    'Join lesson', 'Book', 'Start', 'Assign', 'Correct', 'Completed',
]


def load(loc):
    text = (FRONT / loc / 'i18n.js').read_text(encoding='utf-8')
    body = text[text.index('{'):text.rindex('}') + 1]
    return json.loads(body)


def has_arabic(s):
    return any('\u0600' <= c <= '\u06FF' or '\u0750' <= c <= '\u077F' for c in s)


def main():
    failures = []
    dicts = {}
    en_src = (FRONT / 'shared' / 'app.js').read_text(encoding='utf-8')

    d_en = load('en')
    if d_en:
        failures.append('en/i18n.js must be an identity dictionary (empty)')
    dicts['en'] = d_en

    for loc in ('ar', 'fr'):
        try:
            d = load(loc)
        except Exception as e:
            failures.append(f'{loc}/i18n.js does not parse: {e}')
            continue
        dicts[loc] = d
        if len(d) < 100:
            failures.append(f'{loc}: only {len(d)} entries (expected >= 100)')
        empties = [k for k, v in d.items() if not v.strip()]
        if empties:
            failures.append(f'{loc}: empty translations for {len(empties)} keys, e.g. {empties[:3]}')

    ar = dicts.get('ar', {})
    untranslated_ar = [k for k, v in ar.items() if not has_arabic(v)]
    if len(untranslated_ar) > len(ar) * 0.05:
        failures.append(f'ar: {len(untranslated_ar)} values without Arabic script, e.g. {untranslated_ar[:3]}')

    for loc in ('ar', 'fr'):
        d = dicts.get(loc, {})
        missing = [k for k in COMMON_LABELS if k not in d]
        if missing:
            print(f'WARN {loc}: missing optional-but-recommended labels: {missing}')

    # every key must still exist verbatim somewhere in the English core,
    # otherwise the key points at renamed UI text and will silently stop matching
    stale = [k for k in dicts.get('ar', {}) if len(k) > 3 and k not in en_src]
    if stale:
        print(f'WARN ar: {len(stale)} keys not found in shared/app.js (possibly stale): {stale[:5]}')
    stale_fr = [k for k in dicts.get('fr', {}) if len(k) > 3 and k not in en_src]
    if stale_fr:
        print(f'WARN fr: {len(stale_fr)} keys not found in shared/app.js (possibly stale): {stale_fr[:5]}')

    print(f"en: identity | ar: {len(dicts.get('ar', {}))} entries | fr: {len(dicts.get('fr', {}))} entries")
    if failures:
        print('\nFAILED:')
        for f in failures:
            print(' -', f)
        sys.exit(1)
    print('i18n check OK')


if __name__ == '__main__':
    main()
