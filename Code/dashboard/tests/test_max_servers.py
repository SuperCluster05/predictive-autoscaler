import os

import pytest

from frontend.max_servers import read_max_servers, validate_max_servers, write_max_servers
from frontend.models import DataSourceError


def test_write_creates_file_with_just_the_number(tmp_path):
    path = tmp_path / "max_servers.txt"
    assert write_max_servers(path, 3) == 3
    assert path.read_text() == "3"  # digits only: easy for the controller to parse
    assert read_max_servers(path) == 3


def test_write_replaces_existing_value_and_leaves_no_temp_files(tmp_path):
    path = tmp_path / "max_servers.txt"
    path.write_text("2\n")
    write_max_servers(path, 5)
    assert read_max_servers(path) == 5
    assert os.listdir(tmp_path) == ["max_servers.txt"]


@pytest.mark.parametrize("bad", [0, 6, -1, 100, 2.5, "abc", "", None, True, "3.5"])
def test_invalid_values_are_rejected_and_nothing_is_written(tmp_path, bad):
    path = tmp_path / "max_servers.txt"
    path.write_text("4")
    with pytest.raises(DataSourceError):
        write_max_servers(path, bad)
    assert path.read_text() == "4"
    assert os.listdir(tmp_path) == ["max_servers.txt"]


def test_valid_boundaries_and_numeric_strings():
    assert validate_max_servers(1) == 1 and validate_max_servers(5) == 5
    assert validate_max_servers("3") == 3 and validate_max_servers(4.0) == 4


def test_missing_folder_is_an_error_and_is_not_created(tmp_path):
    path = tmp_path / "config" / "max_servers.txt"
    with pytest.raises(DataSourceError) as err:
        write_max_servers(path, 2)
    assert "folder not found" in str(err.value)
    assert not (tmp_path / "config").exists()


def test_read_handles_missing_blank_and_invalid_files(tmp_path):
    path = tmp_path / "max_servers.txt"
    assert read_max_servers(path) is None
    path.write_text("")
    assert read_max_servers(path) is None
    path.write_text("many")
    assert read_max_servers(path) is None
    path.write_text(" 4\n")
    assert read_max_servers(path) == 4
