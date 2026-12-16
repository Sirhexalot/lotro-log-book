"""Bounded list records: the browser receives relations, never a full catalogue."""
import re


TASK_LABELS = {'Auftrag', 'Task', 'Tâche'}


def task_rows(records, pages, other_deed=()):
    """One row per quest or deed: what a list needs, nothing localised twice."""
    def belegt(value):
        # "other" is the client's placeholder for "no recorded area", not a name.
        text = str(value or '').strip()
        return '' if text.lower() in ('other', 'none', 'unknown') else text

    def places_of(row):
        if isinstance(row.get('geo'), list) and row.get('geo'):
            keys = row.get('gek') or []
            out = []
            for index, labels in enumerate(row.get('geo') or []):
                labels = list(labels or [])
                if not labels:
                    continue
                key_path = list(keys[index]) if index < len(keys) and keys[index] else []
                region = belegt(labels[0] if len(labels) > 0 else '')
                zone = belegt(labels[1] if len(labels) > 1 else '')
                area = belegt(labels[2] if len(labels) > 2 else '')
                if not (region or zone or area):
                    continue
                item = {
                    'region': region, 'zone': zone, 'area': area,
                    'region_key': key_path[0] if len(key_path) > 0 else '',
                    'zone_key': key_path[1] if len(key_path) > 1 else '',
                    'area_key': key_path[2] if len(key_path) > 2 else '',
                }
                if item not in out:
                    out.append(item)
            return out
        if isinstance(row.get('gpl'), list) and any(
                key in row for key in ('reg', 'zon', 'gpl')):
            out = []
            for pair in row.get('gpl') or []:
                if not pair:
                    continue
                region = belegt(pair[0] if len(pair) > 0 else '')
                area = belegt(pair[1] if len(pair) > 1 else '')
                if region or area:
                    item = {'region': region, 'area': area}
                    if item not in out:
                        out.append(item)
            if not out:
                for region in row.get('reg') or []:
                    region = belegt(region)
                    if region:
                        out.append({'region': region, 'area': ''})
            return out
        region, area = belegt(row.get('r')), belegt(row.get('z'))
        return [{'region': region, 'area': area}] if (region or area) else []

    result = {}
    for ident, row in records.items():
        facts = pages[ident].get('facts') or []
        level = re.search(r'\d+', str(row.get('l') or ''))
        kind = row.get('type') or (facts[0]['text'] if facts else '')
        places = places_of(row)
        if places and 'zone' in places[0]:
            summary_region = places[0]['region']
            summary_area = ' › '.join(part for part in (places[0].get('zone'), places[0].get('area')) if part)
            if not summary_area:
                summary_area = places[0].get('zone') or ''
        else:
            summary_region = places[0]['region'] if places else ''
            summary_area = places[0]['area'] if places else ''
        flags = [key for key in ('dy', 'rp', 'ix', 'ls') if row.get(key)]
        if row.get('gr') == 1:
            flags.append('gr1')
        elif row.get('gr') == 2:
            flags.append('gr2')
        # Task-board quests carry the client's "Task" category in every language;
        # the neutral catalogue also marks them with topic=task.
        if str(row.get('a') or '') in TASK_LABELS or row.get('topic') == 'task' \
                or row.get('cid') == 112:
            flags.append('tb')
        result[ident] = {
            'id': ident, 'name': row['n'],
            # The client's quest category mixes areas, classes and story kinds.
            # It is recorded for the page text, but it is no usable filter.
            # An unrecorded deed kind stays empty instead of "Weitere Tat".
            'type': '' if kind in other_deed else kind,
            'type_key': row.get('dtype') or '',
            'flags': flags,
            'region': summary_region,
            'area': summary_area,
            'places': places,
            'level': int(level.group()) if level else None,
            'rewards': sorted({r[0] for r in row.get('rw') or []}),
            'points': row.get('lp') or 0,
        }
    return result
