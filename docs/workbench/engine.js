(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.PMWorkbenchEngine = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const MAX_MINOR = 100_000_000; // CAD 1,000,000.00; exact integer cents.
  const ALLOW_VENDOR = "VND1001";
  const ALLOW_RECIPIENTS = ["SYN-RECIPIENT-01", "SYN-RECIPIENT-02"];
  const CURRENCY = "CAD";

  function normalizeEntityId(value) {
    if (typeof value !== "string") return "";
    return value.trim().replace(/[-_\s]+/g, "").toUpperCase();
  }
  function parseMinor(value, label, allowZero) {
    if (typeof value !== "string" || !/^\d+(?:\.\d{1,2})?$/.test(value.trim())) {
      throw new Error(label + " must be a plain decimal amount with no more than 2 decimal places.");
    }
    const parts = value.trim().split(".");
    const minor = BigInt(parts[0]) * 100n + BigInt((parts[1] || "").padEnd(2, "0") || "0");
    if (minor > BigInt(MAX_MINOR)) throw new Error(label + " exceeds the demo limit of CAD 1,000,000.00.");
    if (!allowZero && minor <= 0n) throw new Error(label + " must be greater than zero.");
    return Number(minor);
  }
  function toDecimal(minor) {
    return Math.floor(minor / 100) + "." + String(minor % 100).padStart(2, "0");
  }
  function validateIdentifier(value, label) {
    if (typeof value !== "string" || !/^[A-Za-z0-9][A-Za-z0-9 _-]{0,31}$/.test(value)) {
      throw new Error(label + " must be 1–32 letters or digits; spaces, hyphens and underscores are allowed after the first character.");
    }
  }
  function evaluate(input) {
    validateIdentifier(input.vendorId, "Current vendor ID");
    validateIdentifier(input.recipientId, "Current recipient ID");
    validateIdentifier(input.currentRecordId, "Current record ID");
    const currentMinor = parseMinor(input.currentAmount, "Current amount", false);
    const singleCapMinor = parseMinor(input.maxSingle, "Individual cap", false);
    const cumulativeCapMinor = parseMinor(input.maxCumulative, "Cumulative vendor cap", false);
    const previousMinor = parseMinor(input.previousAmount || "0", "Prior row amount", true);
    const previousRecordId = input.previousRecordId || "SYN-PREVIOUS-01";
    const previousVendorId = input.previousVendorId || input.vendorId;
    const previousRecipientId = input.previousRecipientId || input.recipientId;
    if (previousMinor > 0) {
      validateIdentifier(previousRecordId, "Prior row record ID");
      validateIdentifier(previousVendorId, "Prior row vendor ID");
      validateIdentifier(previousRecipientId, "Prior row recipient ID");
    }
    const normalizedVendorId = normalizeEntityId(input.vendorId);
    if (!normalizedVendorId) throw new Error("Vendor ID must contain at least one letter or digit.");
    const rows = [];
    if (previousMinor > 0) rows.push({ recordId: previousRecordId, vendorId: previousVendorId, recipientId: previousRecipientId, amountMinor: previousMinor, isCurrent: false });
    rows.push({ recordId: input.currentRecordId, vendorId: input.vendorId, recipientId: input.recipientId, amountMinor: currentMinor, isCurrent: true });

    const counts = new Map();
    for (const row of rows) {
      const key = normalizeEntityId(row.recordId);
      if (key) counts.set(key, (counts.get(key) || 0) + 1);
    }
    const vendorTotals = new Map();
    const refusedVendor = input.priorRefusal ? normalizedVendorId : "";
    const results = rows.map((row, index) => {
      const codes = [];
      const normalizedRecordId = normalizeEntityId(row.recordId);
      const normalizedRowVendor = normalizeEntityId(row.vendorId);
      if (!normalizedRecordId) codes.push("MISSING_RECORD_ID");
      else if (counts.get(normalizedRecordId) > 1) codes.push("DUPLICATE_BATCH_ID");
      if (row.amountMinor <= 0) codes.push("AMOUNT_MALFORMED");
      if (row.amountMinor > singleCapMinor) codes.push("AMOUNT_OVER_CAP");
      if (normalizedRowVendor !== normalizeEntityId(ALLOW_VENDOR)) codes.push("VENDOR_NOT_ALLOWLISTED");
      if (!ALLOW_RECIPIENTS.includes(row.recipientId)) codes.push("RECIPIENT_NOT_ALLOWLISTED");
      if (refusedVendor && normalizedRowVendor === refusedVendor) codes.push("REMEMBERED_REFUSAL");
      if (codes.length === 0) {
        const total = (vendorTotals.get(normalizedRowVendor) || 0) + row.amountMinor;
        vendorTotals.set(normalizedRowVendor, total);
        if (total > cumulativeCapMinor) codes.push("ERR_VENDOR_VELOCITY_CAP_EXCEEDED");
      }
      const rowTrace = [
        ["record_id_unique_within_batch", codes.includes("DUPLICATE_BATCH_ID") || codes.includes("MISSING_RECORD_ID"), codes.includes("DUPLICATE_BATCH_ID") ? "DUPLICATE_BATCH_ID" : codes.includes("MISSING_RECORD_ID") ? "MISSING_RECORD_ID" : null],
        ["individual_amount_cap", codes.includes("AMOUNT_OVER_CAP"), codes.includes("AMOUNT_OVER_CAP") ? "AMOUNT_OVER_CAP" : null],
        ["vendor_allowlist", codes.includes("VENDOR_NOT_ALLOWLISTED"), codes.includes("VENDOR_NOT_ALLOWLISTED") ? "VENDOR_NOT_ALLOWLISTED" : null],
        ["recipient_allowlist_exact_match", codes.includes("RECIPIENT_NOT_ALLOWLISTED"), codes.includes("RECIPIENT_NOT_ALLOWLISTED") ? "RECIPIENT_NOT_ALLOWLISTED" : null],
        ["synthetic_prior_refusal", codes.includes("REMEMBERED_REFUSAL"), codes.includes("REMEMBERED_REFUSAL") ? "REMEMBERED_REFUSAL" : null],
        ["cumulative_vendor_cap_in_submitted_batch", codes.includes("ERR_VENDOR_VELOCITY_CAP_EXCEEDED"), codes.includes("ERR_VENDOR_VELOCITY_CAP_EXCEEDED") ? "ERR_VENDOR_VELOCITY_CAP_EXCEEDED" : null]
      ].map(([rule, blocked, reason_code]) => ({ rule, outcome: blocked ? "block" : "pass", reason_code }));
      return {
        record_number: index + 1, record_id: row.recordId, normalized_record_id: normalizedRecordId,
        vendor_id: row.vendorId, normalized_vendor_id: normalizedRowVendor, recipient_id: row.recipientId,
        amount_minor_units: row.amountMinor, amount: toDecimal(row.amountMinor),
        role: row.isCurrent ? "current" : "prior row in this synthetic batch",
        decision: codes.length ? "BLOCK" : "ALLOW", reason_codes: [...new Set(codes)], rule_trace: rowTrace
      };
    });
    const current = results.find((row) => row.role === "current");
    const currentVendor = current.normalized_vendor_id;
    const acceptedPriorMinor = results.filter((row) => row.role !== "current" && row.decision === "ALLOW" && row.normalized_vendor_id === currentVendor).reduce((sum, row) => sum + row.amount_minor_units, 0);
    const currentVendorTotal = vendorTotals.get(currentVendor) || 0;
    const proposedMinor = acceptedPriorMinor + current.amount_minor_units;
    return {
      validator: "browser_cva_batch_preflight_educational_subset", currency: CURRENCY,
      decision: current.decision, verdict: current.decision === "ALLOW" ? "ALLOW_UNSIGNED" : "BLOCK",
      reason_codes: current.reason_codes, normalized_vendor_id: normalizedVendorId,
      normalized_record_ids: results.map((row) => row.normalized_record_id),
      semantics: {
        duplicate_scope: "normalized record IDs across the supplied synthetic batch",
        cumulative_grouping: "normalized vendor ID, not recipient ID",
        cumulative_window: "this submitted example batch only; no transaction history is retrieved",
        prior_amount: "one editable synthetic earlier row in this same example batch; counted only if it passes row rules",
        refused_vendor: Boolean(refusedVendor), money_representation: "integer CAD cents"
      },
      caps_minor_units: { individual: singleCapMinor, cumulative_vendor: cumulativeCapMinor },
      exposure_minor_units: { accepted_prior: acceptedPriorMinor, current_proposed: current.amount_minor_units, total_proposed: proposedMinor, accepted_vendor_total: currentVendorTotal },
      rows: results,
      totals: { total_checked: results.length, allowed: results.filter((row) => row.decision === "ALLOW").length, blocked: results.filter((row) => row.decision === "BLOCK").length },
      disclaimer: "Synthetic educational example only. ALLOW_UNSIGNED means only that these limited example rules passed. BLOCK is a local finding; it does not stop a bank or payment service provider. Human approval remains required."
    };
  }
  return { MAX_MINOR, normalizeEntityId, parseMinor, toDecimal, evaluate };
});
