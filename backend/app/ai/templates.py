"""Deterministic explanations: used by the mock provider and whenever generated text fails the guardrail."""

from typing import Any

from app.core.money import format_inr

TEXT = {
    "en": {
        "payable": "You claimed {claimed}. The amount payable is {payable}.",
        "rejected": "You claimed {claimed}. This claim cannot be paid.",
        "final": "After review by our claims team, the approved amount is {payable}.",
        "final_rejected": "After review by our claims team, this claim was not approved.",
        "depreciation": "{amount} was deducted as depreciation, which accounts for wear on replaced parts.",
        "deductible": "A compulsory deductible of {amount}, your share of every claim, applies.",
        "missing": "We still need these documents: {documents}.",
        "ADD_ZERO_DEP": "With a zero-depreciation add-on you would receive {delta} more ({payable} in total).",
        "ADD_DOCUMENT": "Uploading your {document} lets us move this claim forward.",
        "CHANGE_INCIDENT_DATE": "If the incident date was entered wrongly, please correct it.",
        "POLICY_INACTIVE": "The incident date is outside your policy period.",
        "INCIDENT_IN_FUTURE": "The incident date is in the future.",
        "EXCLUDED_CAUSE": "This cause of loss is excluded from your policy.",
    },
    "hi": {
        "payable": "आपने {claimed} का दावा किया है। देय राशि {payable} है।",
        "rejected": "आपने {claimed} का दावा किया है। इस दावे का भुगतान नहीं किया जा सकता।",
        "final": "हमारी दावा टीम की समीक्षा के बाद स्वीकृत राशि {payable} है।",
        "final_rejected": "हमारी दावा टीम की समीक्षा के बाद यह दावा स्वीकृत नहीं हुआ।",
        "depreciation": "पुर्ज़ों की घिसावट (मूल्यह्रास) के लिए {amount} घटाए गए हैं।",
        "deductible": "{amount} की अनिवार्य कटौती लागू होती है, जो हर दावे में आपका हिस्सा है।",
        "missing": "हमें अभी ये दस्तावेज़ चाहिए: {documents}।",
        "ADD_ZERO_DEP": "ज़ीरो-डेप्रिसिएशन ऐड-ऑन होने पर आपको {delta} अधिक (कुल {payable}) मिलते।",
        "ADD_DOCUMENT": "{document} अपलोड करने पर दावा आगे बढ़ सकेगा।",
        "CHANGE_INCIDENT_DATE": "यदि दुर्घटना की तारीख गलत दर्ज हुई है, तो कृपया उसे ठीक करें।",
        "POLICY_INACTIVE": "घटना की तारीख आपकी पॉलिसी अवधि के बाहर है।",
        "INCIDENT_IN_FUTURE": "घटना की तारीख भविष्य की है।",
        "EXCLUDED_CAUSE": "नुकसान का यह कारण आपकी पॉलिसी में शामिल नहीं है।",
    },
    "kn": {
        "payable": "ನೀವು {claimed} ಕ್ಲೇಮ್ ಮಾಡಿದ್ದೀರಿ. ಪಾವತಿಸಬೇಕಾದ ಮೊತ್ತ {payable}.",
        "rejected": "ನೀವು {claimed} ಕ್ಲೇಮ್ ಮಾಡಿದ್ದೀರಿ. ಈ ಕ್ಲೇಮ್ ಅನ್ನು ಪಾವತಿಸಲು ಸಾಧ್ಯವಿಲ್ಲ.",
        "final": "ನಮ್ಮ ಕ್ಲೇಮ್ ತಂಡದ ಪರಿಶೀಲನೆಯ ನಂತರ ಅನುಮೋದಿತ ಮೊತ್ತ {payable}.",
        "final_rejected": "ನಮ್ಮ ಕ್ಲೇಮ್ ತಂಡದ ಪರಿಶೀಲನೆಯ ನಂತರ ಈ ಕ್ಲೇಮ್ ಅನುಮೋದನೆಯಾಗಿಲ್ಲ.",
        "depreciation": "ಭಾಗಗಳ ಸವಕಳಿಗಾಗಿ {amount} ಕಡಿತಗೊಳಿಸಲಾಗಿದೆ.",
        "deductible": "ಪ್ರತಿ ಕ್ಲೇಮ್‌ನಲ್ಲಿ ನಿಮ್ಮ ಪಾಲಾದ {amount} ಕಡ್ಡಾಯ ಕಡಿತ ಅನ್ವಯಿಸುತ್ತದೆ.",
        "missing": "ನಮಗೆ ಇನ್ನೂ ಈ ದಾಖಲೆಗಳು ಬೇಕು: {documents}.",
        "ADD_ZERO_DEP": "ಝೀರೋ-ಡಿಪ್ರಿಸಿಯೇಶನ್ ಆಡ್-ಆನ್ ಇದ್ದಿದ್ದರೆ ನಿಮಗೆ {delta} ಹೆಚ್ಚು (ಒಟ್ಟು {payable}) ಸಿಗುತ್ತಿತ್ತು.",
        "ADD_DOCUMENT": "{document} ಅಪ್‌ಲೋಡ್ ಮಾಡಿದರೆ ಕ್ಲೇಮ್ ಮುಂದುವರಿಯುತ್ತದೆ.",
        "CHANGE_INCIDENT_DATE": "ಘಟನೆಯ ದಿನಾಂಕ ತಪ್ಪಾಗಿ ನಮೂದಾಗಿದ್ದರೆ ದಯವಿಟ್ಟು ಸರಿಪಡಿಸಿ.",
        "POLICY_INACTIVE": "ಘಟನೆಯ ದಿನಾಂಕ ನಿಮ್ಮ ಪಾಲಿಸಿ ಅವಧಿಯ ಹೊರಗಿದೆ.",
        "INCIDENT_IN_FUTURE": "ಘಟನೆಯ ದಿನಾಂಕ ಭವಿಷ್ಯದ್ದಾಗಿದೆ.",
        "EXCLUDED_CAUSE": "ಹಾನಿಯ ಈ ಕಾರಣವು ನಿಮ್ಮ ಪಾಲಿಸಿಯಲ್ಲಿ ಒಳಗೊಂಡಿಲ್ಲ.",
    },
}

DOCUMENT_NAMES = {
    "en": {
        "REPAIR_INVOICE": "repair invoice",
        "DRIVING_LICENCE": "driving licence",
        "FIR": "FIR",
        "RC": "RC",
    },
    "hi": {"REPAIR_INVOICE": "मरम्मत बिल", "DRIVING_LICENCE": "ड्राइविंग लाइसेंस", "FIR": "FIR", "RC": "RC"},
    "kn": {"REPAIR_INVOICE": "ದುರಸ್ತಿ ಬಿಲ್", "DRIVING_LICENCE": "ಚಾಲನಾ ಪರವಾನಗಿ", "FIR": "FIR", "RC": "RC"},
}


def explanation(decision: dict[str, Any], counterfactuals: list[dict], lang: str) -> str:
    text, names = TEXT[lang], DOCUMENT_NAMES[lang]
    claimed = format_inr(decision["claimed_paise"])
    payable = decision["payable_paise"]
    sentences = []

    if payable > 0:
        sentences.append(text["payable"].format(claimed=claimed, payable=format_inr(payable)))
        deducted = sum(line["deduction_paise"] for line in decision["lines"])
        if deducted:
            sentences.append(text["depreciation"].format(amount=format_inr(deducted)))
        if decision["deductible_paise"]:
            sentences.append(text["deductible"].format(amount=format_inr(decision["deductible_paise"])))
    else:
        sentences.append(text["rejected"].format(claimed=claimed))
        sentences += [text[f["code"]] for f in decision["hard_rule_failures"]]

    if decision.get("final_status") == "REJECTED":
        sentences.append(text["final_rejected"])
    elif decision.get("final_payable_paise") is not None and decision["final_payable_paise"] != payable:
        sentences.append(text["final"].format(payable=format_inr(decision["final_payable_paise"])))

    if decision["missing_documents"] and not decision.get("final_status"):
        documents = ", ".join(names[d] for d in decision["missing_documents"])
        sentences.append(text["missing"].format(documents=documents))

    if not decision.get("final_status"):
        for item in counterfactuals:
            change, _, argument = item["change"].partition(":")
            sentences.append(
                text[change].format(
                    delta=format_inr(item["delta_paise"]),
                    payable=format_inr(item["new_payable_paise"]),
                    document=names.get(argument, argument),
                )
            )
    return " ".join(sentences)


def summary(context: dict[str, Any]) -> str:
    parts = [
        f"{context['type'].replace('_', ' ').title()} claim for {format_inr(context['claimed_paise'])}; "
        f"rules engine payable {format_inr(context['engine_payable_paise'])}."
    ]
    if context["hard_rule_failures"]:
        parts.append(f"Hard rule failures: {', '.join(context['hard_rule_failures'])}.")
    if context["missing_documents"]:
        parts.append(f"Missing documents: {', '.join(context['missing_documents'])}.")
    flagged = [c["message"] for c in context["checks"] if c["status"] != "PASS"]
    parts.append(" ".join(flagged) if flagged else "All document checks passed.")
    signals = ", ".join(s["detail"] for s in context["risk_signals"]) or "no signals"
    parts.append(f"Risk {context['risk_level']} ({context['risk_score']}/100): {signals}.")
    return " ".join(parts)
