"""Generate Community App Store metadata from the inspected UPK manifest."""

from common import APP_ID, package_name, versions


def english(entries):
    return next(item for item in entries if item["langName"] == "en-US")


def validate_manifest(manifest, version):
    version_info = manifest["version"]
    access = manifest["baseAccessInfo"]
    if (manifest["appId"], manifest["arch"], manifest["productSeries"],
            version_info["version"], manifest["isDockerApp"], manifest["tagTypes"],
            access["portInfo"]["port"], access["openType"],
            manifest["checkParameter"]["portChecker"]["portFlag"]) != (
            APP_ID, "amd64", "nasync", version, True, ["media"], "8090", "tab", 8090):
        raise ValueError("UPK identity, architecture, category, version or desktop port is incorrect")
    if not any(item["name"] == "com.ugreen.docker" for item in manifest["dependList"]):
        raise ValueError("UGOS Docker dependency is missing from the UPK")
    params = manifest["installParameters"]["list"]
    if [(p["key"], p["paramType"], p["isRequired"], p["multi"]) for p in params] != [
        ("DATA_PATH", 1, True, False)
    ]:
        raise ValueError("Expected one required folder picker in the UPK")
    return params


def catalog_entry(build, manifest, assets):
    version = build["upk_version"]
    tag = build["upstream_tag"]
    if versions(tag, int(version.split(".")[-1]))[1] != version:
        raise ValueError("Release tagged with a mismatched upstream version")
    params = validate_manifest(manifest, version)
    text = english(manifest["i18n"])
    return {
        "appname": manifest["appId"],
        "display_name": text["name"],
        "description": text["description"],
        "homepage_url": text["official"],
        "version": tag,
        "upk_version": version,
        "category": manifest["tagTypes"][0],
        "platforms": [manifest["arch"]],
        "service_port": int(manifest["baseAccessInfo"]["portInfo"]["port"]),
        "icon_url": assets["icon.png"]["browser_download_url"],
        "download_urls": {"amd64": assets[package_name(version)]["browser_download_url"]},
        "install_params": [
            {"key": p["key"], "name": english(p["i18ns"])["name"],
             "description": english(p["i18ns"])["description"]}
            for p in params
        ],
    }
