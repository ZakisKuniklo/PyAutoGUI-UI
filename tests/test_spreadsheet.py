"""Testes unitários para leitura de planilhas (.xlsx/.csv), normalização, intervalo e filtros."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
WORKSPACE_DIR = ROOT_DIR.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from pyautogui_ui.models import FilterRule, SpreadsheetConfig, TypeTextBlock  # noqa: E402
from pyautogui_ui.services import (  # noqa: E402
    SpreadsheetError,
    find_missing_placeholders,
    interpolate_template,
    load_spreadsheet,
    normalize_cell,
    normalize_headers,
    resolve_rows,
)


class TestSpreadsheetService(unittest.TestCase):
    def test_normalize_headers_empty_and_duplicates_rn04(self) -> None:
        raw = ["Nome", "", "Nome", "Email", "Nome", "   "]
        self.assertEqual(
            normalize_headers(raw),
            ["Nome", "Coluna_2", "Nome_2", "Email", "Nome_3", "Coluna_6"],
        )

    def test_normalize_cell_none_and_types_rn05(self) -> None:
        self.assertEqual(normalize_cell(None), "")
        self.assertEqual(normalize_cell(10.0), "10")
        self.assertEqual(normalize_cell(10.5), "10.5")
        self.assertEqual(normalize_cell("João Conceição"), "João Conceição")

    def test_load_csv_semicolon_utf8_and_filters(self) -> None:
        csv_path = WORKSPACE_DIR / "Test environment" / "data" / "clientes_teste.csv"
        self.assertTrue(csv_path.exists(), f"CSV de teste não encontrado em {csv_path}")

        matrix = load_spreadsheet(csv_path, has_header=True)
        self.assertEqual(matrix.file_type, "csv")
        self.assertEqual(matrix.headers, ["ID", "Nome", "Email", "Departamento", "Status", "Observacao"])
        self.assertEqual(matrix.total_rows, 10)
        self.assertEqual(matrix.row_as_dict(0)["Nome"], "João Conceição")
        # Linha 3 tem Observacao vazia -> ""
        self.assertEqual(matrix.row_as_dict(2)["Observacao"], "")

        # Sem cabeçalho
        matrix_no_hdr = load_spreadsheet(csv_path, has_header=False)
        self.assertEqual(matrix_no_hdr.headers[0], "Coluna_1")
        self.assertEqual(matrix_no_hdr.total_rows, 11)

    def test_load_csv_comma_and_cp1252_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "dados_latin.csv"
            p.write_bytes("Nome,Cidade\r\nJoão,São Paulo\r\nMaria,Curitiba\r\n\r\n".encode("cp1252"))
            matrix = load_spreadsheet(p, has_header=True)
            self.assertEqual(matrix.headers, ["Nome", "Cidade"])
            self.assertEqual(matrix.total_rows, 2)
            self.assertEqual(matrix.row_as_dict(0)["Cidade"], "São Paulo")

    def test_load_xlsx_sheets_range_and_filters_rn10(self) -> None:
        xlsx_path = WORKSPACE_DIR / "Test environment" / "data" / "clientes_teste.xlsx"
        if not xlsx_path.exists():
            self.skipTest("clientes_teste.xlsx ainda não foi gerado.")

        matrix = load_spreadsheet(xlsx_path, sheet_name="Clientes", has_header=True)
        self.assertEqual(matrix.file_type, "xlsx")
        self.assertIn("Clientes", matrix.sheet_names)
        self.assertIn("SemCabecalho", matrix.sheet_names)
        # 15 linhas de dados (linha vazia final removida)
        self.assertEqual(matrix.total_rows, 15)
        self.assertEqual(matrix.row_as_dict(0)["Nome"], "João Conceição")

        # Testa RN-10: intervalo 5..12 + Status == Pendente (case-insensitive)
        cfg = SpreadsheetConfig(
            file_path=str(xlsx_path),
            sheet_name="Clientes",
            has_header=True,
            row_start=5,
            row_end=12,
            filters=[FilterRule(column="Status", operator="equals", value="pendente", case_sensitive=False)],
        )
        selected = resolve_rows(matrix, cfg)
        self.assertTrue(len(selected) > 0)
        for row in selected:
            self.assertGreaterEqual(row.row_number, 5)
            self.assertLessEqual(row.row_number, 12)
            self.assertEqual(row.values["Status"], "Pendente")

        # Testa segunda aba sem cabeçalho
        matrix2 = load_spreadsheet(xlsx_path, sheet_name="SemCabecalho", has_header=False)
        self.assertEqual(matrix2.total_rows, 5)
        self.assertEqual(matrix2.headers[0], "Coluna_1")

    def test_filter_operators_and_logic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "filtros.csv"
            p.write_text(
                "Nome;Status;Obs\n"
                "Ana;Pendente;Urgente\n"
                "Bruno;Pendente;\n"
                "Carla;Concluido;Urgente\n"
                "Diego;Cancelado;Normal\n",
                encoding="utf-8",
            )
            matrix = load_spreadsheet(p, has_header=True)

            # AND: Status equals Pendente AND Obs not_empty -> apenas Ana (linha 1)
            cfg = SpreadsheetConfig(
                file_path=str(p),
                filters=[
                    FilterRule(column="Status", operator="equals", value="Pendente"),
                    FilterRule(column="Obs", operator="not_empty"),
                ],
            )
            rows = resolve_rows(matrix, cfg)
            self.assertEqual([r.row_number for r in rows], [1])
            self.assertEqual(rows[0].values["Nome"], "Ana")

            # is_empty -> Bruno (linha 2)
            cfg_empty = SpreadsheetConfig(
                file_path=str(p),
                filters=[FilterRule(column="Obs", operator="is_empty")],
            )
            self.assertEqual([r.row_number for r in resolve_rows(matrix, cfg_empty)], [2])

            # contains + not_equals
            cfg_contains = SpreadsheetConfig(
                file_path=str(p),
                filters=[
                    FilterRule(column="Obs", operator="contains", value="urg"),
                    FilterRule(column="Status", operator="not_equals", value="Pendente"),
                ],
            )
            self.assertEqual([r.row_number for r in resolve_rows(matrix, cfg_contains)], [3])

    def test_interpolate_and_missing_placeholders(self) -> None:
        out = interpolate_template("Olá {Nome} - Obs: {Observacao}", {"Nome": "João", "Observacao": ""})
        self.assertEqual(out, "Olá João - Obs: ")

        missing = find_missing_placeholders(
            [TypeTextBlock(text="{Nome} {Inexistente}")],
            available_headers=["Nome", "Email"],
        )
        self.assertEqual(missing, [(1, "Inexistente")])

    def test_invalid_file_raises_spreadsheet_error(self) -> None:
        with self.assertRaises(SpreadsheetError):
            load_spreadsheet("arquivo_inexistente_12345.xlsx")

    def test_xlsx_skips_hidden_rows_and_trailing_empty_columns(self) -> None:
        import openpyxl

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "filtrada.xlsx"
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Cargos"
            ws.append(["Cargo", "Função", None, ""])
            ws.append(["Advogado Jr", "Advogado Jr", None, None])
            ws.append(["Linha Oculta", "Oculta", None, None])
            ws.append(["Almoxarife Pl", "Almoxarife Pl (ADM)", None, None])
            ws.row_dimensions[3].hidden = True
            wb.save(p)

            matrix = load_spreadsheet(p, sheet_name="Cargos", has_header=True)
            self.assertEqual(matrix.headers, ["Cargo", "Função"])
            self.assertEqual(matrix.total_rows, 2)
            self.assertEqual(matrix.row_as_dict(0)["Cargo"], "Advogado Jr")
            self.assertEqual(matrix.row_as_dict(1)["Função"], "Almoxarife Pl (ADM)")


if __name__ == "__main__":
    unittest.main()
