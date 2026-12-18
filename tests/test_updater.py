from veil.resources import find_resource
from veil.updater import is_newer_version, parse_update_payload, parse_version


def test_version_comparison_and_manifest_parsing():
    assert parse_version("v0.2.0") == (0, 2, 0)
    assert is_newer_version("0.2.0", "0.1.0") is True
    assert is_newer_version("v1.0.0", "0.9.9") is True
    assert is_newer_version("0.1.0", "0.1.0") is False

    # Custom update.json manifest
    info = parse_update_payload(
        {
            "version": "0.2.0",
            "download_url": "https://example.com/VeilSetup-0.2.0.exe",
            "sha256": "ABCD",
            "notes": "Added PAYG mode",
        },
        current_version="0.1.0",
    )
    assert info is not None
    assert info.version == "0.2.0"
    assert info.sha256 == "abcd"

    # GitHub Releases API format
    gh = parse_update_payload(
        {
            "tag_name": "v0.3.1",
            "body": "Performance & update fixes",
            "assets": [
                {"name": "source.zip", "browser_download_url": "https://example.com/src.zip"},
                {"name": "VeilSetup-0.3.1.exe", "browser_download_url": "https://example.com/VeilSetup-0.3.1.exe"},
            ],
        },
        current_version="0.1.0",
    )
    assert gh is not None
    assert gh.version == "0.3.1"
    assert gh.download_url.endswith("VeilSetup-0.3.1.exe")


def test_find_resource_markdown_and_silero():
    assert find_resource("AGENT.md") is not None
    assert find_resource("MEET_AGENT.md") is not None
