"""The search language of NotesCTL (docs/commands.md#search), compiled to SQL over the table "notes n"."""
import re
import unicodedata
from datetime import datetime, timedelta

FACETS = {'link', 'attachment', 'checklist', 'image', 'video', 'audio', 'pdf', 'table'}
WORD = re.compile(r'\s*(?:([()])|(-)(?=[^\s)])|((?:[\w]+:)?(?:[<>]=?|=)?"(?:\\.|[^"\\])*"?|[^\s()"]+))')
COMPARE = re.compile(r'(>=|<=|>|<|=)?\s*(.+)$')


class QueryError(ValueError):
    pass


def fold(text):
    """Without case or accents, so that "cancion" finds "Canción"."""
    if text.isascii():
        return text.lower()
    return ''.join(c for c in unicodedata.normalize('NFKD', text.casefold()) if not unicodedata.combining(c))


def ms(date):
    return int(date.timestamp() * 1000)


def period(text):
    """The first moment of a year, month or day, and the first one after it."""
    for form, days in ('%Y', 366), ('%Y-%m', 31), ('%Y-%m-%d', 1):
        try:
            start = datetime.strptime(text, form)
        except ValueError:
            continue
        end = start + timedelta(days=days)
        return ms(start), ms(end if days == 1 else end.replace(day=1) if days == 31 else datetime(start.year + 1, 1, 1))
    raise QueryError('Dates look like 2026, 2026-09 or 2026-09-01.')


def unquote(text):
    if not text.startswith('"'):
        return text
    return re.sub(r'\\(["\\])', r'\1', text[1:-1] if len(text) > 1 and text.endswith('"') else text[1:])


def term(word):
    field, colon, value = word.partition(':')
    field = field.lower()
    if word.startswith('"') or not colon:
        if word.lower() == 'pinned':
            return 'n.pinned', []
        return 'instr(n.folded, ?) > 0', [fold(unquote(word))]
    if field in ('created', 'modified', 'words'):
        sign, value = COMPARE.match(value or ' ').groups()
        value = unquote(value.strip())
        if field == 'words':
            if not value.isdecimal():
                raise QueryError('words: needs a number.')
            return f'n.words {sign or "="} ?', [int(value)]
        start, end = period(value)
        return {'>': (f'n.{field} >= ?', [end]), '>=': (f'n.{field} >= ?', [start]), '<': (f'n.{field} < ?', [start]), '<=': (f'n.{field} < ?', [end])}.get(
            sign, (f'n.{field} >= ? AND n.{field} < ?', [start, end]))
    value = unquote(value)
    if field == 'title':
        return 'instr(n.ftitle, ?) > 0', [fold(value)]
    if field == 'body':
        return 'instr(substr(n.folded, length(n.ftitle) + 1), ?) > 0', [fold(value)]
    if field == 'text':
        return 'instr(n.folded, ?) > 0', [fold(value)]
    if field == 'folder':
        return 'n.folder IN (SELECT id FROM folders WHERE fold(name) = ?)', [fold(value)]
    if field == 'tag':
        return "n.id IN (SELECT note FROM refs WHERE kind = 'tag' AND value = ?)", [fold(value.lstrip('#'))]
    if field == 'has':
        if value.lower() not in FACETS:
            raise QueryError('has: takes link, attachment, checklist, image, video, audio, pdf or table.')
        return "n.id IN (SELECT note FROM refs WHERE kind = 'has' AND value = ?)", [value.lower()]
    if field == 'checklist' and value.lower() in ('open', 'done'):
        return 'n.items > n.done' if value.lower() == 'open' else 'n.items > 0 AND n.items = n.done', []
    if field == 'pinned' and value.lower() in ('true', 'false'):
        return f'n.pinned = {int(value.lower() == "true")}', []
    return 'instr(n.folded, ?) > 0', [fold(word)]  # "10:30" or an address is text


def compile_query(text):
    """The WHERE condition and its values."""
    tokens, at = [], 0
    text = text.rstrip()
    while at < len(text):
        match = WORD.match(text, at)
        if not match:
            raise QueryError('This search is not complete.')
        tokens.append('NOT' if match.group(2) else match.group(1) or match.group(3))
        at = match.end()
    if len(tokens) > 256:
        raise QueryError('This search is too long.')
    values = []

    def peek():
        return tokens[0].upper() if tokens else ''

    def either(depth):
        parts = [both(depth)]
        while peek() == 'OR':
            tokens.pop(0)
            parts.append(both(depth))
        return ' OR '.join(parts) if len(parts) == 1 else f'({" OR ".join(parts)})'

    def both(depth):
        parts = [one(depth)]
        while tokens and peek() not in ('OR', ')'):
            if peek() == 'AND':
                tokens.pop(0)
            parts.append(one(depth))
        return ' AND '.join(parts)

    def one(depth):
        if depth > 64 or peek() in ('', ')', 'AND', 'OR'):
            raise QueryError('This search is not complete.')
        token = tokens.pop(0)
        if token.upper() == 'NOT':
            return f'NOT {one(depth + 1)}'
        if token == '(':
            inner = either(depth + 1)
            if peek() == ')':
                tokens.pop(0)
            return f'({inner})'
        sql, found = term(token)
        values.extend(found)
        return f'({sql})'

    where = either(0) if tokens else '1'
    if tokens:
        raise QueryError('This search is not complete.')
    return where, values
