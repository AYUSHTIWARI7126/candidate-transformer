"""Unit tests for src/parsers/*."""
import csv

from src.parsers.csv_parser import RecruiterCSVParser
from src.parsers.pdf_parser import ResumePDFParser


class TestRecruiterCSVParser:
    def test_parses_well_formed_csv(self, tmp_path):
        csv_path = tmp_path / "recruiter.csv"
        csv_path.write_text("name,email,phone,current_company,title\nJane Doe,jane@example.com,+14155550100,Acme,Engineer\n")

        result = RecruiterCSVParser().parse(str(csv_path))

        assert result.success is True
        assert result.fields["name"] == "Jane Doe"
        assert result.fields["email"] == "jane@example.com"

    def test_missing_file_fails_gracefully(self):
        result = RecruiterCSVParser().parse("/nonexistent/path.csv")

        assert result.success is False
        assert "not found" in result.error.lower()

    def test_header_only_csv_fails_gracefully(self, tmp_path):
        csv_path = tmp_path / "empty.csv"
        csv_path.write_text("name,email\n")

        result = RecruiterCSVParser().parse(str(csv_path))

        assert result.success is False
        assert result.fields == {}

    def test_ignores_unexpected_columns(self, tmp_path):
        csv_path = tmp_path / "extra.csv"
        csv_path.write_text("name,email,unexpected_column\nJane,jane@example.com,whatever\n")

        result = RecruiterCSVParser().parse(str(csv_path))

        assert "unexpected_column" not in result.fields

    def test_case_insensitive_headers(self, tmp_path):
        csv_path = tmp_path / "caps.csv"
        csv_path.write_text("NAME,EMAIL\nJane Doe,jane@example.com\n")

        result = RecruiterCSVParser().parse(str(csv_path))

        assert result.fields["name"] == "Jane Doe"

    def test_empty_values_are_dropped_not_kept_as_empty_string(self, tmp_path):
        csv_path = tmp_path / "blanks.csv"
        csv_path.write_text("name,email,phone\nJane Doe,,\n")

        result = RecruiterCSVParser().parse(str(csv_path))

        assert "email" not in result.fields
        assert "phone" not in result.fields


class TestResumePDFParser:
    def test_missing_file_fails_gracefully(self):
        result = ResumePDFParser().parse("/nonexistent/resume.pdf")

        assert result.success is False
        assert "not found" in result.error.lower()

    def test_corrupted_pdf_fails_gracefully(self, tmp_path):
        bad_pdf = tmp_path / "corrupt.pdf"
        bad_pdf.write_bytes(b"this is not a real pdf file")

        result = ResumePDFParser().parse(str(bad_pdf))

        assert result.success is False
        assert result.error is not None

    def test_extracts_email_from_real_resume(self):
        result = ResumePDFParser().parse("samples/resume.pdf")

        assert result.success is True
        assert result.fields.get("email") == "priya.sharma@example.com"

    def test_extracts_name_from_real_resume(self):
        result = ResumePDFParser().parse("samples/resume.pdf")

        assert result.fields.get("full_name") == "Priya Sharma"

    def test_extracts_skills_section_from_real_resume(self):
        result = ResumePDFParser().parse("samples/resume.pdf")

        assert "Python" in result.fields.get("skills_raw", "")
