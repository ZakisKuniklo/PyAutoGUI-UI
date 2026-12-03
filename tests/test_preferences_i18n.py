"""Testes automatizados para Preferências do usuário, parâmetros PyAutoGUI e i18n (pt-BR/en-US)."""

from __future__ import annotations

import ast
import sys
import tempfile
import threading
import tkinter as tk
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from pyautogui_ui.models import (  # noqa: E402
    AppPreferences,
    AutomationProject,
    ClickBlock,
    ExecutionConfig,
    FilterRule,
    PyAutoGUISettings,
    TypeTextBlock,
    WaitBlock,
)
from pyautogui_ui.services import (  # noqa: E402
    AutomationExecutor,
    DryRunBackend,
    PreferencesError,
    export_python_script,
    get_catalog,
    get_language,
    load_preferences,
    save_preferences,
    save_project,
    set_language,
    t,
)
from pyautogui_ui.ui.app import PyAutoGUIApp  # noqa: E402
from pyautogui_ui.ui.preferences_dialog import PreferencesDialog  # noqa: E402


class TestPreferencesAndI18n(unittest.TestCase):
    def setUp(self) -> None:
        set_language("pt_BR")

    def tearDown(self) -> None:
        set_language("pt_BR")

    def test_i18n_catalog_key_parity_and_fallback(self) -> None:
        pt = get_catalog("pt_BR")
        en = get_catalog("en_US")
        self.assertGreater(len(pt), 100)
        self.assertEqual(
            set(pt.keys()),
            set(en.keys()),
            "Catálogos pt_BR.json e en_US.json devem possuir exatamente as mesmas chaves.",
        )

        set_language("en_US")
        self.assertEqual(get_language(), "en_US")
        self.assertEqual(t("topbar.preferences"), "Preferences")
        self.assertEqual(WaitBlock(value=250, unit="ms").summary(), "Wait 250 ms")
        self.assertEqual(
            FilterRule(column="Status", operator="equals", value="Pending").summary(),
            'Status equals "Pending"',
        )

        # Fallback para chave inexistente retorna a própria chave
        self.assertEqual(t("chave.inexistente.xyz"), "chave.inexistente.xyz")

        # Idioma desconhecido faz fallback seguro para pt_BR
        self.assertEqual(set_language("fr_FR"), "pt_BR")
        self.assertEqual(t("topbar.preferences"), "Preferências")

    def test_preferences_validation_and_persistence_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            prefs_file = Path(tmp) / "preferences.json"

            # Arquivo ausente retorna defaults seguros
            default_loaded = load_preferences(prefs_file)
            self.assertEqual(default_loaded.language, "pt_BR")
            self.assertTrue(default_loaded.pyautogui.failsafe)

            custom = AppPreferences(
                language="en_US",
                default_countdown_seconds=5,
                default_minimize_on_run=True,
                paste_settle_seconds=0.12,
                pyautogui=PyAutoGUISettings(
                    pause=0.25,
                    failsafe=False,
                    minimum_duration=0.2,
                    minimum_sleep=0.03,
                    darwin_catch_up_time=0.02,
                    log_screenshots=True,
                    log_screenshots_limit=25,
                ),
            )
            save_preferences(custom, prefs_file)
            reloaded = load_preferences(prefs_file)
            self.assertEqual(reloaded, custom)

            # Arquivo corrompido nunca quebra a inicialização
            prefs_file.write_text("{corrompido", encoding="utf-8")
            self.assertEqual(load_preferences(prefs_file).language, "pt_BR")

        # Validações de limites
        self.assertTrue(len(PyAutoGUISettings(pause=-0.1).validate()) > 0)
        self.assertTrue(len(PyAutoGUISettings(minimum_duration=-1).validate()) > 0)
        self.assertTrue(len(PyAutoGUISettings(minimum_sleep=-0.01).validate()) > 0)
        self.assertTrue(len(PyAutoGUISettings(darwin_catch_up_time=-0.01).validate()) > 0)
        self.assertTrue(len(PyAutoGUISettings(log_screenshots_limit=0).validate()) > 0)
        self.assertTrue(len(AppPreferences(default_countdown_seconds=11).validate()) > 0)
        with self.assertRaises(PreferencesError):
            save_preferences(AppPreferences(paste_settle_seconds=-0.5), Path("unused.json"))

    def test_executor_applies_pyautogui_settings_and_failsafe_off(self) -> None:
        # Quando FAILSAFE=False nas preferências, check_failsafe não dispara FailSafeTriggered
        backend = DryRunBackend(failsafe_on_check_call=1)
        done = threading.Event()
        events = []

        def on_event(ev) -> None:
            events.append(ev)
            if ev.kind == "finished":
                done.set()

        prefs = AppPreferences(
            paste_settle_seconds=0.2,
            pyautogui=PyAutoGUISettings(
                pause=0.3,
                failsafe=False,
                minimum_duration=0.25,
                minimum_sleep=0.04,
                darwin_catch_up_time=0.02,
                log_screenshots=True,
                log_screenshots_limit=15,
            ),
        )
        # Projeto sobrescreve pause_seconds para 0.45 (precedência RN-12)
        proj = AutomationProject(
            execution=ExecutionConfig(mode="single", countdown_seconds=1, pause_seconds=0.45),
            blocks=[ClickBlock(x=10, y=20), WaitBlock(value=10, unit="ms")],
        )

        executor = AutomationExecutor(backend=backend, on_event=on_event, slice_seconds=0.01, time_scale=0.0)
        self.assertEqual(executor.start(proj, skip_countdown=True, preferences=prefs), [])
        self.assertTrue(done.wait(timeout=2.0))
        executor.join(timeout=1.0)

        self.assertFalse(backend.failsafe_enabled)
        self.assertAlmostEqual(backend.pause_seconds, 0.45)
        self.assertAlmostEqual(backend.paste_settle_seconds, 0.2)
        self.assertEqual(backend.applied_settings, prefs.pyautogui)
        self.assertEqual(events[-1].finish_status, "completed")

    def test_exporter_emits_custom_pyautogui_preferences(self) -> None:
        prefs = AppPreferences(
            paste_settle_seconds=0.18,
            pyautogui=PyAutoGUISettings(
                pause=0.2,
                failsafe=False,
                minimum_duration=0.25,
                minimum_sleep=0.03,
                darwin_catch_up_time=0.02,
                log_screenshots=True,
                log_screenshots_limit=20,
            ),
        )
        proj = AutomationProject(
            name="Prefs Export",
            execution=ExecutionConfig(mode="single", countdown_seconds=2, pause_seconds=0.35),
            blocks=[TypeTextBlock(text="Olá", input_mode="paste_utf8")],
        )
        code = export_python_script(proj, preferences=prefs)
        ast.parse(code)
        self.assertIn("pyautogui.FAILSAFE = False", code)
        self.assertIn("PAUSE_SECONDS = 0.35", code)
        self.assertIn("pyautogui.MINIMUM_DURATION = 0.25", code)
        self.assertIn("pyautogui.MINIMUM_SLEEP = 0.03", code)
        self.assertIn("pyautogui.DARWIN_CATCH_UP_TIME = 0.02", code)
        self.assertIn("pyautogui.LOG_SCREENSHOTS = True", code)
        self.assertIn("pyautogui.LOG_SCREENSHOTS_LIMIT = 20", code)
        self.assertIn("wait_with_failsafe(0.18)", code)

    def test_ui_preferences_dialog_failsafe_confirmation_and_live_language_switch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            prefs_path = Path(tmp) / "preferences.json"
            proj_path = Path(tmp) / "projeto_salvo.json"

            try:
                root = tk.Tk()
                root.withdraw()
            except tk.TclError as exc:
                self.skipTest(f"Sem display gráfico para Tkinter: {exc}")

            backend = DryRunBackend()
            app = PyAutoGUIApp(root, dry_run=True, backend=backend, preferences_path=prefs_path)
            try:
                # Adiciona bloco para garantir que trocar idioma não perde o projeto aberto (RN-13)
                app.add_block(WaitBlock(value=250, unit="ms"))
                self.assertIn("SEQUÊNCIA DE BLOCOS", app._seq_title_var.get())

                # 1) Diálogo de Preferências recusa desativar FAILSAFE quando usuário cancela o alerta (RN-01)
                dlg_deny = PreferencesDialog(root, app.preferences, confirm_disable_failsafe=lambda: False)
                root.update()
                dlg_deny._failsafe_var.set(False)
                dlg_deny._on_save()
                self.assertIsNone(dlg_deny.result)
                self.assertTrue(dlg_deny._failsafe_var.get())
                dlg_deny._on_cancel()

                # 2) Diálogo confirma desativar FAILSAFE e troca idioma para en_US + valores customizados
                dlg_ok = PreferencesDialog(root, app.preferences, confirm_disable_failsafe=lambda: True)
                root.update()
                dlg_ok._lang_var.set("English (US)")
                dlg_ok._pause_var.set("0,4")
                dlg_ok._countdown_var.set("6")
                dlg_ok._minimize_var.set(True)
                dlg_ok._failsafe_var.set(False)
                dlg_ok._on_save()
                self.assertIsNotNone(dlg_ok.result)
                assert dlg_ok.result is not None

                app.apply_preferences(dlg_ok.result, persist=True)
                root.update()

                # UI atualizada imediatamente para en_US sem perder os blocos abertos!
                self.assertEqual(len(app.project.blocks), 1)
                self.assertIn("BLOCK SEQUENCE (1 block)", app._seq_title_var.get())
                self.assertEqual(app._palette_title_lbl.cget("text"), "BLOCK PALETTE")
                self.assertIn("DISABLED", app._failsafe_lbl.cget("text"))
                self.assertEqual(app._block_cards[0]._summary_lbl.cget("text"), "Wait 250 ms")

                # 3) Precedência RN-12: Novo projeto herda defaults das preferências
                app.new_project(confirm=False)
                self.assertAlmostEqual(app.project.execution.pause_seconds, 0.4)
                self.assertEqual(app.project.execution.countdown_seconds, 6)
                self.assertTrue(app.project.execution.minimize_on_run)

                # Projeto .json salvo sobrescreve para a sessão sem alterar preferences.json
                saved_proj = AutomationProject(
                    name="Saved",
                    execution=ExecutionConfig(mode="single", countdown_seconds=2, pause_seconds=0.15, minimize_on_run=False),
                    blocks=[ClickBlock(x=10, y=20)],
                )
                save_project(saved_proj, proj_path)
                self.assertTrue(app.open_project_file(proj_path, show_dialogs=False))
                self.assertAlmostEqual(app.project.execution.pause_seconds, 0.15)
                self.assertEqual(app.project.execution.countdown_seconds, 2)
                # Preferências em disco continuam intactas (pause=0.4, countdown=6)
                persisted = load_preferences(prefs_path)
                self.assertAlmostEqual(persisted.pyautogui.pause, 0.4)
                self.assertEqual(persisted.default_countdown_seconds, 6)

                # 4) Restaurar Padrões no diálogo volta para pt_BR e FAILSAFE=True
                dlg_reset = PreferencesDialog(root, app.preferences)
                root.update()
                dlg_reset._on_restore_defaults()
                dlg_reset._on_save()
                self.assertIsNotNone(dlg_reset.result)
                assert dlg_reset.result is not None
                app.apply_preferences(dlg_reset.result, persist=True)
                self.assertEqual(get_language(), "pt_BR")
                self.assertTrue(app.preferences.pyautogui.failsafe)
                self.assertIn("Ativo", app._failsafe_lbl.cget("text"))
            finally:
                app.shutdown()


if __name__ == "__main__":
    unittest.main()
