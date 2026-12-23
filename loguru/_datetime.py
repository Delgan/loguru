import re
from calendar import day_abbr, day_name, month_abbr, month_name
from datetime import datetime as datetime_
from datetime import timedelta, timezone
from functools import lru_cache, partial
from math import floor
from time import localtime, strftime

tokens = r"H{1,2}|h{1,2}|m{1,2}|s{1,2}|S+|YYYY|YY|M{1,4}|D{1,4}|Z{1,2}|zz|A|X|x|E|Q|dddd|ddd|d"

pattern = re.compile(r"(?:{0})|\[(?:{0}|!UTC|)\]".format(tokens))


def _builtin_datetime_formatter(is_utc, format_string, dt):
    if is_utc:
        dt = dt.astimezone(timezone.utc)
    return dt.strftime(format_string)


def _loguru_datetime_formatter(is_utc, format_string, formatters, dt):
    if is_utc:
        dt = dt.astimezone(timezone.utc)
    t = dt.timetuple()
    args = tuple(f(t, dt) for f in formatters)
    return format_string % args


def _default_datetime_formatter(dt):
    return "%04d-%02d-%02d %02d:%02d:%02d.%03d %s" % (
        dt.year,
        dt.month,
        dt.day,
        dt.hour,
        dt.minute,
        dt.second,
        dt.microsecond // 1000,
        _format_timezone(dt, sep=":"),
    )


def _iso_millis_formatter(dt):
    return "%04d-%02d-%02d %02d:%02d:%02d.%03d" % (
        dt.year,
        dt.month,
        dt.day,
        dt.hour,
        dt.minute,
        dt.second,
        dt.microsecond // 1000,
    )


def _iso_seconds_formatter(dt):
    return "%04d-%02d-%02d %02d:%02d:%02d" % (
        dt.year,
        dt.month,
        dt.day,
        dt.hour,
        dt.minute,
        dt.second,
    )


def _hms_formatter(dt):
    return "%02d:%02d:%02d" % (dt.hour, dt.minute, dt.second)


_timezone_cache = {}


def _format_timezone(dt, *, sep):
    tzinfo = dt.tzinfo or timezone.utc
    utcoffset = tzinfo.utcoffset(dt)
    key = (utcoffset, sep)
    z = _timezone_cache.get(key)
    if z is not None:
        return z
    offset = utcoffset.total_seconds()
    sign = "+" if offset >= 0 else "-"
    (h, m), s = divmod(abs(offset) // 60, 60), abs(offset) % 60
    z = "%s%02d%s%02d" % (sign, h, sep, m)
    if s > 0:
        if s.is_integer():
            z += "%s%02d" % (sep, s)
        else:
            z += "%s%09.06f" % (sep, s)
    if len(_timezone_cache) < 64:
        _timezone_cache[key] = z
    return z


@lru_cache(maxsize=32)
def _compile_format(spec):
    if spec == "YYYY-MM-DD HH:mm:ss.SSS Z":
        return _default_datetime_formatter
    if spec == "YYYY-MM-DD HH:mm:ss.SSS":
        return _iso_millis_formatter
    if spec == "YYYY-MM-DD HH:mm:ss":
        return _iso_seconds_formatter
    if spec == "HH:mm:ss":
        return _hms_formatter

    is_utc = spec.endswith("!UTC")

    if is_utc:
        spec = spec[:-4]

    if not spec:
        spec = "%Y-%m-%dT%H:%M:%S.%f%z"

    if "%" in spec:
        return partial(_builtin_datetime_formatter, is_utc, spec)

    if "SSSSSSS" in spec:
        raise ValueError(
            "Invalid time format: the provided format string contains more than six successive "
            "'S' characters. This may be due to an attempt to use nanosecond precision, which "
            "is not supported."
        )

    rep = {
        "YYYY": ("%04d", lambda t, dt: t.tm_year),
        "YY": ("%02d", lambda t, dt: t.tm_year % 100),
        "Q": ("%d", lambda t, dt: (t.tm_mon - 1) // 3 + 1),
        "MMMM": ("%s", lambda t, dt: month_name[t.tm_mon]),
        "MMM": ("%s", lambda t, dt: month_abbr[t.tm_mon]),
        "MM": ("%02d", lambda t, dt: t.tm_mon),
        "M": ("%d", lambda t, dt: t.tm_mon),
        "DDDD": ("%03d", lambda t, dt: t.tm_yday),
        "DDD": ("%d", lambda t, dt: t.tm_yday),
        "DD": ("%02d", lambda t, dt: t.tm_mday),
        "D": ("%d", lambda t, dt: t.tm_mday),
        "dddd": ("%s", lambda t, dt: day_name[t.tm_wday]),
        "ddd": ("%s", lambda t, dt: day_abbr[t.tm_wday]),
        "d": ("%d", lambda t, dt: t.tm_wday),
        "E": ("%d", lambda t, dt: t.tm_wday + 1),
        "HH": ("%02d", lambda t, dt: t.tm_hour),
        "H": ("%d", lambda t, dt: t.tm_hour),
        "hh": ("%02d", lambda t, dt: (t.tm_hour - 1) % 12 + 1),
        "h": ("%d", lambda t, dt: (t.tm_hour - 1) % 12 + 1),
        "mm": ("%02d", lambda t, dt: t.tm_min),
        "m": ("%d", lambda t, dt: t.tm_min),
        "ss": ("%02d", lambda t, dt: t.tm_sec),
        "s": ("%d", lambda t, dt: t.tm_sec),
        "S": ("%d", lambda t, dt: dt.microsecond // 100000),
        "SS": ("%02d", lambda t, dt: dt.microsecond // 10000),
        "SSS": ("%03d", lambda t, dt: dt.microsecond // 1000),
        "SSSS": ("%04d", lambda t, dt: dt.microsecond // 100),
        "SSSSS": ("%05d", lambda t, dt: dt.microsecond // 10),
        "SSSSSS": ("%06d", lambda t, dt: dt.microsecond),
        "A": ("%s", lambda t, dt: "AM" if t.tm_hour < 12 else "PM"),
        "Z": ("%s", lambda t, dt: _format_timezone(dt, sep=":")),
        "ZZ": ("%s", lambda t, dt: _format_timezone(dt, sep="")),
        "zz": ("%s", lambda t, dt: (dt.tzinfo or timezone.utc).tzname(dt) or ""),
        "X": ("%d", lambda t, dt: floor(dt.timestamp())),
        "x": ("%d", lambda t, dt: floor(dt.timestamp()) * 1000000 + dt.microsecond),
    }

    format_string = ""
    formatters = []
    pos = 0

    for match in pattern.finditer(spec):
        start, end = match.span()
        format_string += spec[pos:start]
        pos = end

        token = match.group(0)

        try:
            specifier, formatter = rep[token]
        except KeyError:
            format_string += token[1:-1]
        else:
            format_string += specifier
            formatters.append(formatter)

    format_string += spec[pos:]

    return partial(_loguru_datetime_formatter, is_utc, format_string, formatters)


class datetime(datetime_):  # noqa: N801
    def __format__(self, fmt):
        return _compile_format(fmt)(self)


def _fallback_tzinfo(timestamp):
    utc_naive = datetime_.fromtimestamp(timestamp, tz=timezone.utc).replace(tzinfo=None)
    offset = datetime_.fromtimestamp(timestamp) - utc_naive
    seconds = offset.total_seconds()
    zone = strftime("%Z")
    return timezone(timedelta(seconds=seconds), zone)


@lru_cache(maxsize=16)
def _make_timezone(seconds, zone):
    return timezone(timedelta(seconds=seconds), zone)


def _get_tzinfo(timestamp):
    try:
        local = localtime(timestamp)
    except (OSError, OverflowError):
        # The "localtime()" can overflow on some platforms when the timestamp is too large.
        # Not sure the fallback won't also overflow, though.
        return _fallback_tzinfo(timestamp)

    try:
        seconds = local.tm_gmtoff
        zone = local.tm_zone
    except AttributeError:
        # The attributes were not availanble on all platforms before Python 3.6.
        return _fallback_tzinfo(timestamp)

    try:
        return _make_timezone(seconds, zone)
    except ValueError:
        # The number of seconds returned by "tm_gmtoff" might be invalid on Windows (year 2038+).
        # Curiously, the fallback workaround does not exhibit the same problem.
        return _fallback_tzinfo(timestamp)


def aware_now():
    now = datetime_.now()
    timestamp = now.timestamp()
    tzinfo = _get_tzinfo(timestamp)

    # Compatibility workaround for Python 3.5.
    fold = getattr(now, "fold", 0)
    kwargs = {"fold": fold} if fold else {}

    return datetime(
        now.year,
        now.month,
        now.day,
        now.hour,
        now.minute,
        now.second,
        now.microsecond,
        tzinfo,
        **kwargs,
    )
