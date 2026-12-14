"""City names (owner fix): one format everywhere, "City, ST".
The record keeps the precise place ("Red Hook, Brooklyn"); lists, reports and Agent 19 group New York City neighborhoods under
their borough ("Brooklyn, NY")."""
import re

BOROUGH = {'brooklyn': 'Brooklyn', 'bronx': 'Bronx', 'the bronx': 'Bronx', 'queens': 'Queens', 'manhattan': 'Manhattan',
           'staten island': 'Staten Island', 'new york': 'Manhattan'}
# Neighborhoods that OpenStreetMap or websites give without their borough (New York City only, so state must be NY).
HOODS = {
    'Queens': ['astoria', 'long island city', 'flushing', 'forest hills', 'jackson heights', 'laurelton', 'glendale', 'jamaica', 'corona',
               'elmhurst', 'woodside', 'sunnyside', 'bayside', 'fresh meadows', 'kew gardens', 'rego park', 'maspeth', 'middle village',
               'ozone park', 'richmond hill', 'steinway', 'whitestone', 'college point', 'far rockaway', 'howard beach', 'fresh pond junction'],
    'Brooklyn': ['williamsburg', 'greenpoint', 'bushwick', 'red hook', 'park slope', 'bay ridge', 'sunset park', 'borough park', 'flatbush',
                 'cobble hill', 'clinton hill', 'dumbo', 'bensonhurst', 'canarsie', 'crown heights', 'bedford-stuyvesant', 'east new york',
                 'gowanus', 'south slope', 'brownsville', 'sheepshead bay', 'coney island', 'gravesend', 'midwood', 'dyker heights', 'fresh pond'],
    'Bronx': ['van nest', 'mott haven', 'hunts point', 'fordham', 'riverdale', 'pelham bay', 'throgs neck', 'morris park', 'parkchester'],
    'Manhattan': ['upper east side', 'upper west side', 'harlem', 'manhattanville', 'tribeca', 'soho', 'chelsea', 'midtown', 'financial district',
                  'lower east side', 'east village', 'west village', 'greenwich village', 'murray hill', 'inwood', 'washington heights'],
}
HOOD = {h: b for b, hs in HOODS.items() for h in hs}
JUNK = re.compile(r"(?i)^(?:.*?\b(?:st|street|ave|avenue|rd|road|blvd|boulevard|dr|drive|ln|lane|way|pl|place|pkwy|parkway|hwy|highway|"
                  r"ct|court|plaza|west|east|north|south)\b\.?\s+|[A-Z]\s+)+(?=[A-Za-z])")
SMALL = {'of', 'the', 'and', 'on', 'upon', 'in'}


def title(s):
    """'BROOKLYN' -> 'Brooklyn', 'mt. vernon' -> 'Mt. Vernon'; mixed case is kept."""
    if s and (s.isupper() or s.islower()):
        return ' '.join(w if (i and w.lower() in SMALL) else w[:1].upper() + w[1:].lower() for i, w in enumerate(s.split()))
    return s


def clean(city, state=''):
    """Precise place for the record: casing fixed, street fragments removed, 'neighborhood, Borough' kept."""
    c = ' '.join(str(city or '').replace(' ', ' ').split()).strip(' ,.')
    if not c:
        return ''
    c = title(c)
    if ',' in c:
        hood, tail = [x.strip() for x in c.rsplit(',', 1)]
        if tail.lower() in BOROUGH and state in ('NY', ''):
            hood = JUNK.sub('', hood).strip(' ,.')
            b = BOROUGH[tail.lower()]
            return f'{title(hood)}, {b}' if hood and hood.lower() not in BOROUGH else b
        return c
    low = c.lower()
    for b in sorted(BOROUGH, key=len, reverse=True):          # "Dean St. Brooklyn", "G Brooklyn", "Street Brooklyn" -> "Brooklyn"
        if low.endswith(' ' + b) and b != 'new york' and state in ('NY', ''):
            return BOROUGH[b]
    c = re.sub(r'^(?:N|S|E|W|NE|NW|SE|SW)\s+(?=[A-Z][a-z])', '', c)   # "NW Atlanta" -> "Atlanta"
    stripped = JUNK.sub('', c).strip(' ,.')                  # "Ludlow St New York" -> "New York"
    return stripped or c


def group(city, state=''):
    """City used in lists and reports: New York City neighborhoods roll up to their borough."""
    c = clean(city, state)
    if state != 'NY' or not c:
        return c
    if ',' in c:
        tail = c.rsplit(',', 1)[1].strip().lower()
        if tail in BOROUGH:
            return BOROUGH[tail]
    low = c.lower()
    if low in BOROUGH and low != 'new york':
        return BOROUGH[low]
    return HOOD.get(low, c)


def label(city, state='', precise=False):
    """'City, ST' (or 'ST' / '' when unknown)."""
    c = clean(city, state) if precise else group(city, state)
    return ', '.join(x for x in (c, state) if x)


def metro(m):
    """'New York NY' -> 'New York, NY'."""
    m = ' '.join(str(m or '').split())
    x = re.fullmatch(r'(.+?),?\s+([A-Z]{2})', m)
    return f'{x[1]}, {x[2]}' if x else m
