"""Excel workbook export for company research results."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Protocol

from ._protocols import CompanyResearchContext
from ._shared import log
from .models import CompanyResult

if TYPE_CHECKING:
    import pandas as pd
    from openpyxl.cell.cell import Cell, MergedCell
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.workbook import Workbook
    from openpyxl.worksheet.worksheet import Worksheet


class _ExcelContext(CompanyResearchContext, Protocol):
    def _write_core_sheets(self, writer: pd.ExcelWriter, results: list[CompanyResult]) -> None: ...

    def _write_project_sheets(
        self, writer: pd.ExcelWriter, results: list[CompanyResult]
    ) -> None: ...

    def _write_risk_sheets(self, writer: pd.ExcelWriter, results: list[CompanyResult]) -> None: ...

    def _write_notes(self, writer: pd.ExcelWriter, results: list[CompanyResult]) -> None: ...

    def _export_map(self, path: str, results: list[CompanyResult]) -> None: ...

    def _format_workbook(self, path: str) -> None: ...


class _ExcelMixin:
    def export_excel(self: _ExcelContext, results: list[CompanyResult], path: str) -> str:
        """Export all result categories to a multi-sheet workbook."""
        import pandas as pd

        with pd.ExcelWriter(path, engine="openpyxl") as writer:
            self._write_core_sheets(writer, results)
            self._write_project_sheets(writer, results)
            self._write_risk_sheets(writer, results)
            self._write_notes(writer, results)
        self._export_map(path, results)
        self._format_workbook(path)
        log.info("Excel exportiert: %s", path)
        return path

    def _write_core_sheets(
        self: CompanyResearchContext, writer: pd.ExcelWriter, results: list[CompanyResult]
    ) -> None:
        import pandas as pd

        # Blatt 1: Zusammenfassung
        df_summary = self.to_summary_dataframe(results)
        df_summary.index = list(range(1, len(df_summary) + 1))
        df_summary.index.name = "Nr"
        df_summary.to_excel(writer, sheet_name="Zusammenfassung")

        # Blatt 2: TAM-Detail
        df_tam = self.to_dataframe(results)
        if not df_tam.empty:
            df_tam.to_excel(writer, sheet_name="TAM_Beihilfen", index=False)

        # Blatt 3: TED-Detail
        df_ted = self.to_ted_dataframe(results)
        if not df_ted.empty:
            df_ted.to_excel(writer, sheet_name="TED_Vergabe", index=False)

        # Blatt 4: HAD-Detail
        df_had = self.to_had_dataframe(results)
        if not df_had.empty:
            df_had.to_excel(writer, sheet_name="HAD_Vergabe", index=False)

        # Blatt 5: NATURA-Detail (mit Standort-Zuordnung)
        natura_data = []
        for r in results:
            for a in r.natura_ffh_nearby:
                natura_data.append(
                    {
                        "Unternehmen": r.company_name,
                        "Geprüft_für": a.get("geprüft_für", ""),
                        "Typ": "FFH",
                        "Gebietsname": a.get("name", ""),
                        "Gebietsnr": a.get("code", ""),
                        "Fläche_ha": a.get("area_ha", ""),
                    }
                )
            for a in r.natura_spa_nearby:
                natura_data.append(
                    {
                        "Unternehmen": r.company_name,
                        "Geprüft_für": a.get("geprüft_für", ""),
                        "Typ": "SPA",
                        "Gebietsname": a.get("name", ""),
                        "Gebietsnr": a.get("code", ""),
                        "Fläche_ha": a.get("area_ha", ""),
                    }
                )
        if natura_data:
            pd.DataFrame(natura_data).to_excel(writer, sheet_name="NATURA_2000", index=False)

    def _write_project_sheets(
        self: CompanyResearchContext, writer: pd.ExcelWriter, results: list[CompanyResult]
    ) -> None:
        import pandas as pd

        # Blatt 6: Kohesio-Detail
        kohesio_data = []
        for r in results:
            for p in r.kohesio_results:
                kohesio_data.append(
                    {
                        "Unternehmen": r.company_name,
                        "Projekt": p.get("title", ""),
                        "Begünstigter": p.get("beneficiary", ""),
                        "Fonds": p.get("fund", ""),
                        "Budget": p.get("total_budget", ""),
                        "EU_Beitrag": p.get("eu_contribution", ""),
                        "Start": p.get("start_date", ""),
                        "Ende": p.get("end_date", ""),
                    }
                )
        if kohesio_data:
            pd.DataFrame(kohesio_data).to_excel(writer, sheet_name="Kohesio_EU", index=False)

        # Blatt 7: HR-Übersicht
        hr_data = []
        for r in results:
            if r.hr_status == "TREFFER":
                hr_data.append(
                    {
                        "Unternehmen": r.company_name,
                        "HR_Name": r.hr_company_name,
                        "Rechtsform": r.hr_legal_form,
                        "Gründung": r.hr_founded,
                        "Kapital": r.hr_capital,
                        "Register": r.hr_registration,
                        "Zweck": r.hr_purpose[:200],
                        "GF_Anzahl": len(r.hr_directors),
                        "Gesellschafter_Anzahl": len(r.hr_shareholders),
                    }
                )
        if hr_data:
            pd.DataFrame(hr_data).to_excel(writer, sheet_name="Handelsregister", index=False)

    def _write_risk_sheets(
        self: CompanyResearchContext, writer: pd.ExcelWriter, results: list[CompanyResult]
    ) -> None:
        import pandas as pd

        # Blatt 8: Red Flags
        flags = self._collect_flags(results)
        if flags:
            pd.DataFrame(flags).to_excel(writer, sheet_name="Red_Flags", index=False)

        # Blatt 9: Geschäftsführer
        df_directors = self.to_directors_dataframe(results)
        if not df_directors.empty:
            df_directors.to_excel(writer, sheet_name="Geschaeftsfuehrer", index=False)

        # Blatt 10: Gesellschafter
        df_shareholders = self.to_shareholders_dataframe(results)
        if not df_shareholders.empty:
            df_shareholders.to_excel(writer, sheet_name="Gesellschafter", index=False)

        # Blatt 11: Finanzkennzahlen
        df_financial = self.to_financial_dataframe(results)
        if not df_financial.empty:
            df_financial.to_excel(writer, sheet_name="Finanzkennzahlen", index=False)

        # Blatt 12: Sanktionslisten
        df_sanctions = self.to_sanctions_dataframe(results)
        if not df_sanctions.empty:
            df_sanctions.to_excel(writer, sheet_name="Sanktionslisten", index=False)

        # Blatt 13: Insolvenzbekanntmachungen
        df_insolvency = self.to_insolvency_dataframe(results)
        if not df_insolvency.empty:
            df_insolvency.to_excel(writer, sheet_name="Insolvenz", index=False)

    def _write_notes(
        self: CompanyResearchContext, writer: pd.ExcelWriter, results: list[CompanyResult]
    ) -> None:
        import pandas as pd

        # Blatt 14: Hinweise (Erläuterungen zu fehlenden/unvollständigen Daten)
        hinweise_rows = []
        for r in results:
            notes = []
            # Check for null Umsatz
            has_null_revenue = any(kpi.get("revenue") is None for kpi in r.hr_financial_kpi)
            if has_null_revenue and r.hr_status == "TREFFER":
                notes.append(
                    {
                        "Unternehmen": r.company_name,
                        "Bereich": "Finanzkennzahlen",
                        "Hinweis": (
                            "Umsatzerlöse nicht veröffentlicht. GmbH nutzt Erleichterungen "
                            "nach §§ 326/327 HGB. Bilanzsumme und Jahresüberschuss "
                            "sind verfügbar."
                        ),
                    }
                )
            if r.hr_status == "TREFFER" and not r.hr_financial_kpi:
                notes.append(
                    {
                        "Unternehmen": r.company_name,
                        "Bereich": "Finanzkennzahlen",
                        "Hinweis": "Keine Finanzdaten in der HR-API verfügbar.",
                    }
                )
            if r.insolvency_status == "FEHLER":
                notes.append(
                    {
                        "Unternehmen": r.company_name,
                        "Bereich": "Insolvenz",
                        "Hinweis": (
                            "Insolvenzportal (insolvenzbekanntmachungen.de) war nicht "
                            "erreichbar. Manuelle Prüfung empfohlen."
                        ),
                    }
                )
            if r.natura_status == "KEIN_TREFFER":
                default_radius = self.natura.buffer_meters if self.natura else 5000
                radius = getattr(self, "_natura_buffer_meters", default_radius)
                notes.append(
                    {
                        "Unternehmen": r.company_name,
                        "Bereich": "NATURA 2000",
                        "Hinweis": (
                            "Keine Schutzgebiete im Umkreis von "
                            f"{radius}m "
                            "um den Firmenstandort gefunden."
                        ),
                    }
                )
            hinweise_rows.extend(notes)
        if hinweise_rows:
            pd.DataFrame(hinweise_rows).to_excel(writer, sheet_name="Hinweise", index=False)

    def _export_map(self: CompanyResearchContext, path: str, results: list[CompanyResult]) -> None:
        try:
            map_path = path.rsplit(".", 1)[0] + "_NATURA_Karte.html"
            self.generate_natura_map(results, save_html=map_path)
        except Exception as exc:
            log.warning("NATURA-Karte konnte nicht erstellt werden: %s", exc)

    def _format_workbook(self, path: str) -> None:
        try:
            from openpyxl import load_workbook
            from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
            from openpyxl.utils import get_column_letter

            workbook = load_workbook(path)
            self._format_sheets(
                workbook, Alignment, Border, Font, PatternFill, Side, get_column_letter
            )
            workbook.save(path)
        except Exception as exc:
            log.warning("Excel-Formatierung fehlgeschlagen (nicht kritisch): %s", exc)

    def _format_sheets(
        self,
        workbook: Workbook,
        Alignment: type[Alignment],
        Border: type[Border],
        Font: type[Font],
        PatternFill: type[PatternFill],
        Side: type[Side],
        get_column_letter: Callable[[int], str],
    ) -> None:
        header_fill = PatternFill("solid", fgColor="4472C4")
        header_font = Font(bold=True, size=10, color="FFFFFF")
        border = Border(bottom=Side(style="thin", color="D9D9D9"))
        for worksheet in workbook.worksheets:
            self._format_header(worksheet, header_fill, header_font, Alignment)
            self._fit_columns(worksheet, get_column_letter)
            self._format_data_cells(worksheet, Alignment, border)
            self._shade_alternate_rows(worksheet, PatternFill)

    @staticmethod
    def _format_header(
        worksheet: Worksheet, fill: PatternFill, font: Font, Alignment: type[Alignment]
    ) -> None:
        for cell in worksheet[1]:
            cell.font = font
            cell.fill = fill
            cell.alignment = Alignment(horizontal="center", wrap_text=True)

    @staticmethod
    def _fit_columns(worksheet: Worksheet, get_column_letter: Callable[[int], str]) -> None:
        for index, cells in enumerate(worksheet.columns, 1):
            header = str(cells[0].value or "")
            width = max((len(str(cell.value or "")) for cell in cells), default=0)
            letter = get_column_letter(index)
            worksheet.column_dimensions[letter].width = min(max(width + 2, len(header) + 2), 40)

    @staticmethod
    def _format_data_cells(
        worksheet: Worksheet, Alignment: type[Alignment], border: Border
    ) -> None:
        for row in worksheet.iter_rows(min_row=2, max_row=worksheet.max_row):
            for cell in row:
                cell.border = border
                cell.alignment = Alignment(vertical="center")
                _format_numeric_cell(worksheet, cell)
        if worksheet.max_row > 1:
            worksheet.auto_filter.ref = worksheet.dimensions

    @staticmethod
    def _shade_alternate_rows(worksheet: Worksheet, PatternFill: type[PatternFill]) -> None:
        zebra = PatternFill("solid", fgColor="F2F2F2")
        for index in range(3, worksheet.max_row + 1, 2):
            for cell in worksheet[index]:
                cell.fill = zebra


def _format_numeric_cell(worksheet: Worksheet, cell: Cell | MergedCell) -> None:
    if not isinstance(cell.value, (int, float)):
        return
    header = str(worksheet.cell(1, cell.column).value or "").lower()
    if any(
        word in header
        for word in (
            "bilanz",
            "kapital",
            "umsatz",
            "gewinn",
            "aufwand",
            "betrag",
            "budget",
            "beitrag",
            "wert",
            "expenses",
        )
    ):
        cell.number_format = "#,##0.00 €"
    elif any(word in header for word in ("mitarbeiter", "anzahl", "treffer")):
        cell.number_format = "#,##0"
    elif "anteil" in header:
        cell.number_format = "0.0%"
