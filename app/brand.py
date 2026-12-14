"""All branding in one place.

When the LlamaIndex commercial/white-label licence is signed, set EVALUATION = False
and, only if the licence allows it, change ENGINE_NAME / ENGINE_CREDIT to what it permits.
"""

APP_NAME = "PKF OCR"
APP_VERSION = "1.0.0"
FIRM_NAME = "PKF Sridhar & Santhanam LLP"
BRAND_BLUE = "#0055A6"

# Internal evaluation build until the OCRia-nano commercial licence is signed.
EVALUATION = True
# Screen switches (internal build): the evaluation banner and the About & licence
# button are hidden for now. Set back to True to show them again.
SHOW_EVALUATION_BANNER = False
SHOW_ABOUT = False
EVALUATION_NOTICE = (
    "Internal evaluation build. The OCRia-nano commercial licence from LlamaIndex is pending: "
    "do not distribute to staff or clients until it is signed."
)

# Engine attribution required by the OCRia-nano Model License (sections 4(d), 7 and 10).
ENGINE_NAME = "OCRia-nano 1.5"
ENGINE_CREDIT = "OCR engine: OCRia-nano 1.5 by LlamaIndex, Inc., run by LiteParse (Apache-2.0) and ONNX Runtime (MIT)."
ENGINE_LINK = "https://huggingface.co/llamaindex/OCRia-nano"
