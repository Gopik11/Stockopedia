"""The closed set of headline event flags the LLM may assign. Positive flags
feed Growth potential; risk flags lower the Risk profile."""

POSITIVE_FLAGS = ("earnings_beat", "upgrade", "partnership", "approval", "product_launch")
RISK_FLAGS = ("litigation", "regulatory", "clinical_trial", "dilution", "guidance_cut")
ALL_FLAGS = POSITIVE_FLAGS + RISK_FLAGS
