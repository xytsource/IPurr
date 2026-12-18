import hashlib
from pathlib import Path
import re
from urllib.error import URLError
from urllib.request import urlopen

RAW = "https://raw.githubusercontent.com/"
MAX_NOTICE = 1024 * 1024


def version_number(value, prefix=""):
    value = str(value)
    match = re.fullmatch(re.escape(prefix) + r"(\d+\.\d+\.\d+)(?: [^\r\n]*)?", value)
    if not match:
        raise ValueError(f"Unsupported native version: {value}")
    return match.group(1)


def notice_specs(build):
    specs = {}
    for field in ("python_openssl", "cryptography_openssl"):
        version = version_number(build[field], "OpenSSL ")
        specs[f"OpenSSL-{version}"] = (
            (RAW + f"openssl/openssl/openssl-{version}/LICENSE.txt",),
            ("apache license", "version 2.0"),
        )
    version = version_number(build["python_expat"], "expat_")
    tag = "R_" + version.replace(".", "_")
    specs[f"Expat-{version}"] = (
        (RAW + f"libexpat/libexpat/{tag}/expat/COPYING",
         RAW + f"libexpat/libexpat/{tag}/COPYING"),
        ("copyright", "permission is hereby granted"),
    )
    if build.get("python_zlib_ng"):
        version = version_number(build["python_zlib_ng"])
        specs[f"zlib-ng-{version}"] = (
            (RAW + f"zlib-ng/zlib-ng/{version}/LICENSE.md",),
            ("copyright", "altered source versions"),
        )
    else:
        version = version_number(build["python_zlib"])
        specs[f"zlib-{version}"] = (
            (RAW + f"madler/zlib/v{version}/LICENSE",),
            ("copyright", "altered source versions"),
        )
    return specs


def validate_notice(content, markers):
    if not content or len(content) > MAX_NOTICE:
        raise ValueError("Invalid notice size")
    text = content.decode("utf-8-sig").lower()
    if "\x00" in text or "<html" in text or "<!doctype html" in text:
        raise ValueError("Expected plain-text license")
    if not all(marker in text for marker in markers):
        raise ValueError("License text did not match expected terms")


def read_notice(url):
    with urlopen(url, timeout=20) as response:
        if not response.geturl().startswith(RAW):
            raise ValueError("Unexpected notice download origin")
        return response.read(MAX_NOTICE + 1)


def fetch_notices(build, directory, reader=read_notice):
    directory = Path(directory)
    notices = notice_specs(build)
    failures = []
    for component, (urls, markers) in notices.items():
        dest = directory / component
        license_path = dest / "LICENSE.txt"
        if license_path.is_file():
            try:
                validate_notice(license_path.read_bytes(), markers)
                continue
            except (OSError, ValueError, UnicodeError):
                failures.append(f"{component}: existing license requires manual correction")
                continue
        for url in urls:
            try:
                content = reader(url)
                validate_notice(content, markers)
                dest.mkdir(parents=True, exist_ok=True)
                (dest / "SOURCE.txt").write_text(
                    f"{url}\nSHA-256: {hashlib.sha256(content).hexdigest()}\n",
                    encoding="utf-8",
                )
                license_path.write_bytes(content)
                break
            except (OSError, URLError, ValueError, UnicodeError):
                continue
        else:
            failures.append(f"{component}: upstream notice could not be downloaded")
    return failures


def notice_warnings(build, directory):
    try:
        specs = notice_specs(build)
    except (KeyError, ValueError) as error:
        return [f"Native notice version review required: {error}"]
    warnings = []
    for component, (_, markers) in specs.items():
        path = Path(directory) / component / "LICENSE.txt"
        try:
            validate_notice(path.read_bytes(), markers)
        except (OSError, ValueError, UnicodeError):
            warnings.append(f"Missing or invalid native notice: {component}/LICENSE.txt")
    return warnings


SIGNATURE = "BY XYTSOURCE"
