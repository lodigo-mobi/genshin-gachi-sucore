#!/usr/bin/env python3
"""原神キャラクターデータの自動更新。Enka.Network + AnimeGameData を統合し data/characters.json を作る。"""
import datetime, hashlib, json, os, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'characters.json')
MAN = os.path.join(ROOT, 'data', 'manual.json')
ENKA = 'https://raw.githubusercontent.com/EnkaNetwork/API-docs/master/store/'
AGD = 'https://raw.githubusercontent.com/DimbreathBot/AnimeGameData/master/ExcelBinOutput/'
UA = {'User-Agent': 'artifact-score-site-updater/1.0'}


def fetch(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
            return json.load(r)
    except Exception as e:  # 取得失敗でも止めない
        print('WARN fetch failed:', url, e)
        return None


def cid(x):  # IDは文字列・数値どちらでも同じ文字列に統一
    try:
        return str(int(x))
    except (TypeError, ValueError):
        return None


def pick(d, *keys):  # SideIconName / sideIconName などの表記揺れを吸収
    low = {k.lower(): v for k, v in d.items()}
    for k in keys:
        v = low.get(k.lower())
        if v not in (None, ''):
            return v
    return None


def from_enka():
    chars, loc = fetch(ENKA + 'characters.json'), fetch(ENKA + 'loc.json')
    if not isinstance(chars, dict):
        return None
    ja = (loc or {}).get('ja', {})
    out = {}
    for k, v in chars.items():
        i = cid(k)
        icon = pick(v, 'SideIconName')
        if not i or not icon:
            continue
        e = {'SideIconName': icon, 'Element': pick(v, 'Element'),
             'QualityType': pick(v, 'QualityType'), 'WeaponType': pick(v, 'WeaponType')}
        h = pick(v, 'NameTextMapHash')
        if h is not None and ja.get(str(h)):
            e['name'] = ja[str(h)]
        out[i] = {k2: v2 for k2, v2 in e.items() if v2 is not None}
        out[i]['source'] = 'enka'
    return out


def from_agd():
    av = fetch(AGD + 'AvatarExcelConfigData.json')
    if not isinstance(av, list):
        return None
    dep = {cid(e.get('id')): e for e in (fetch(AGD + 'AvatarSkillDepotExcelConfigData.json') or [])}
    sk = {cid(e.get('id')): e for e in (fetch(AGD + 'AvatarSkillExcelConfigData.json') or [])}
    out = {}
    for e in av:
        i = cid(pick(e, 'id', 'avatarId'))
        icon = pick(e, 'sideIconName')
        if not i or not icon or not (10000002 <= int(i) <= 10000899):  # テスト用・NPCを除外
            continue
        d = dep.get(cid(pick(e, 'skillDepotId')))
        elem = (sk.get(cid(d.get('energySkill'))) or {}).get('costElemType') if d else None
        q = pick(e, 'qualityType')
        w = pick(e, 'weaponType')
        r = {'SideIconName': icon, 'name': icon.replace('UI_AvatarIcon_Side_', ''), 'nameFallback': True, 'source': 'agd'}
        if elem: r['Element'] = elem
        if q: r['QualityType'] = q
        if w: r['WeaponType'] = w
        out[i] = r
    return out


def merge_entry(old, new):
    e = dict(old or {})
    for k, v in new.items():
        if k == 'name' and new.get('nameFallback') and e.get('name') and not e.get('nameFallback'):
            continue  # 本物の名前を仮の名前で上書きしない
        e[k] = v
    if 'nameFallback' not in new and new.get('name'):
        e.pop('nameFallback', None)
    e.pop('verified', None)
    return e


def main():
    prev_doc = {}
    if os.path.exists(OUT):
        try:
            prev_doc = json.load(open(OUT, encoding='utf-8'))
        except Exception as e:
            print('WARN old data unreadable:', e)
    prev = prev_doc.get('characters', {})
    enka, agd = from_enka(), from_agd()
    if enka is None and agd is None:
        print('ERROR: 両方のデータソースを取得できませんでした。古いデータを保持します。')
        sys.exit(1)

    merged = {i: dict(v) for i, v in prev.items()}  # 古いデータを保持
    for src in (agd, enka):  # 後に入れたEnkaが優先
        for i, v in (src or {}).items():
            merged[i] = merge_entry(merged.get(i), v)

    try:  # 手動データは「不足分の補完」だけ
        manual = {cid(k): v for k, v in json.load(open(MAN, encoding='utf-8')).get('characters', {}).items()}
    except Exception as e:
        manual = {}
        print('WARN manual.json:', e)
    for i, v in manual.items():
        if not i:
            continue
        cur = merged.setdefault(i, {'source': 'manual'})
        for k, val in v.items():
            if k not in cur or cur[k] in (None, ''):
                cur[k] = val
    merged = dict(sorted(merged.items()))
    version = hashlib.sha1(json.dumps(merged, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]
    added = sorted(set(merged) - set(prev))
    if prev_doc.get('version') == version:
        print('変更なし version', version)
        return
    doc = {'version': version,
           'updatedAt': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
           'sources': {'enka': {'ok': enka is not None, 'count': len(enka or {})},
                       'agd': {'ok': agd is not None, 'count': len(agd or {})},
                       'manual': {'count': len(manual)}},
           'added': added, 'characters': merged}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(doc, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    msg = f'更新 version={version} キャラ数={len(merged)} 新規={added}'
    print(msg)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8').write(msg + '\n')


if __name__ == '__main__':
    main()
