"""Windows: record what happens while the window and its WebView2 browser are created.

Errors raised there happen on a .NET thread. Unhandled, .NET ends the process at once, so the
app vanished without a trace. These hooks log the full error (and show it) before that happens.
Call install() after the window toolkit has loaded and before webview.start().
"""

import startlog


def install() -> None:
    from System import AppDomain, UnhandledExceptionEventHandler
    from webview.platforms import edgechromium, winforms

    def on_unhandled(sender, e):
        err = e.ExceptionObject
        startlog.log.error("Unhandled .NET error (terminating=%s):\n%s", e.IsTerminating, err)
        startlog.show_error(
            "PKF OCR could not open its window",
            f"PKF OCR could not open its window.\n\n{str(err)[:1200]}\n\n"
            f"Please send this file to IT support:\n{startlog.LOG_PATH}")

    AppDomain.CurrentDomain.UnhandledException += UnhandledExceptionEventHandler(on_unhandled)

    chrome_init = edgechromium.EdgeChrome.__init__

    def logged_init(self, form, window, cache_dir):
        startlog.step(f"creating WebView2 control (data folder: {cache_dir})")
        try:
            chrome_init(self, form, window, cache_dir)
        except BaseException:
            startlog.log.exception("WebView2 control could not be created")
            raise
        startlog.step("WebView2 control created, browser starting")

    edgechromium.EdgeChrome.__init__ = logged_init

    ready = edgechromium.EdgeChrome.on_webview_ready

    def logged_ready(self, sender, args):
        if args.IsSuccess:
            startlog.step("WebView2 browser ready")
        else:
            startlog.log.error("WebView2 browser failed to start: %s", args.InitializationException)
            startlog.show_error(
                "PKF OCR could not start Microsoft Edge WebView2",
                "Microsoft Edge WebView2 failed to start on this PC.\n\n"
                f"{str(args.InitializationException)[:1200]}\n\n"
                "This is usually security software or a policy blocking msedgewebview2.exe.\n"
                f"Log file:\n{startlog.LOG_PATH}")
        return ready(self, sender, args)

    edgechromium.EdgeChrome.on_webview_ready = logged_ready

    form_init = winforms.BrowserView.BrowserForm.__init__

    def logged_form(self, *a, **k):
        startlog.step("creating window form")
        try:
            form_init(self, *a, **k)
        except BaseException:
            startlog.log.exception("Window form could not be created")
            raise

    try:
        winforms.BrowserView.BrowserForm.__init__ = logged_form
    except Exception:  # pythonnet-derived class may refuse; the other hooks still apply
        startlog.log.info("form hook not installed")
