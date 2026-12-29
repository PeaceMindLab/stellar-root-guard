(function () {
  "use strict";
  const Engine = window.PMWorkbenchEngine;
  const $ = (id) => document.getElementById(id);
  const fields = {
    vendorId: $("vendor-id"), recipientId: $("recipient-id"), currentRecordId: $("current-record-id"),
    previousRecordId: $("previous-record-id"), previousVendorId: $("previous-vendor-id"), previousRecipientId: $("previous-recipient-id"),
    currentAmount: $("current-amount"), previousAmount: $("previous-amount"),
    maxSingle: $("single-cap"), maxCumulative: $("cumulative-cap"), priorRefusal: $("prior-refusal")
  };
  const moneyPairs = [
    [fields.currentAmount, $("current-amount-range")], [fields.previousAmount, $("previous-amount-range")],
    [fields.maxSingle, $("single-cap-range")], [fields.maxCumulative, $("cumulative-cap-range")]
  ];
  const tabs = Array.from(document.querySelectorAll("[role=tab][data-scenario]"));
  const defaults = {
    valid: { vendorId: "VND-1001", recipientId: "SYN-RECIPIENT-01", currentRecordId: "SYN-PAY-003", previousRecordId: "SYN-PAY-002", previousVendorId: "VND-1001", previousRecipientId: "SYN-RECIPIENT-01", currentAmount: "450.00", previousAmount: "0.00", maxSingle: "500.00", maxCumulative: "750.00", priorRefusal: false },
    duplicate: { vendorId: "VND-1001", recipientId: "SYN-RECIPIENT-01", currentRecordId: "pay 010", previousRecordId: "PAY-010", previousVendorId: "VND-1001", previousRecipientId: "SYN-RECIPIENT-01", currentAmount: "200.00", previousAmount: "50.00", maxSingle: "500.00", maxCumulative: "750.00", priorRefusal: false },
    split: { vendorId: "VND 1001", recipientId: "SYN-RECIPIENT-01", currentRecordId: "SYN-PAY-002", previousRecordId: "SYN-PAY-001", previousVendorId: "VND-1001", previousRecipientId: "SYN-RECIPIENT-02", currentAmount: "400.00", previousAmount: "400.00", maxSingle: "500.00", maxCumulative: "750.00", priorRefusal: false }
  };
  let activeScenario = "valid";
  let latestResult = null;
  let isStale = false;

  function money(minor) {
    return new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD", minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(minor / 100);
  }
  function syncRangeFromText(text, range) {
    try { range.value = String(Engine.parseMinor(text.value, "Amount", true)); }
    catch (_) { /* Keep the range at its last valid value until a valid run. */ }
  }
  function syncTextFromRange(range, text) {
    text.value = Engine.toDecimal(Number(range.value));
    text.dispatchEvent(new Event("input", { bubbles: true }));
  }
  function setScenario(name) {
    activeScenario = name;
    tabs.forEach((tab) => {
      const selected = tab.dataset.scenario === name;
      tab.setAttribute("aria-selected", String(selected));
      tab.tabIndex = selected ? 0 : -1;
    });
    $("workbench").setAttribute("aria-labelledby", tabs.find((tab) => tab.dataset.scenario === name).id);
    const data = defaults[name];
    Object.keys(fields).forEach((key) => {
      if (key === "priorRefusal") fields[key].checked = data[key];
      else fields[key].value = data[key];
    });
    moneyPairs.forEach(([text, range]) => syncRangeFromText(text, range));
    clearResult();
    $("input-error").hidden = true;
  }
  function markStale() {
    if (!latestResult) {
      $("result-status").textContent = "Not run";
      return;
    }
    isStale = true;
    $("result-panel").classList.add("is-stale");
    $("result-status").textContent = "Stale result";
    $("result-status").dataset.verdict = "STALE";
    $("export-json").disabled = true;
    $("result-summary").textContent = "Inputs changed after this run. Run local checks again; the displayed findings are stale.";
  }
  function clearResult() {
    latestResult = null;
    isStale = false;
    $("result-panel").classList.remove("is-stale");
    $("result-status").textContent = "Not run";
    $("result-status").dataset.verdict = "STALE";
    $("result-summary").textContent = "Choose a scenario or edit the example, then select Run local checks. No result is a payment authorization.";
    $("empty-state").hidden = false;
    $("findings-content").hidden = true;
    $("export-json").disabled = true;
    $("reason-list").replaceChildren();
    $("rows-body").replaceChildren();
    $("trace-rows").replaceChildren();
  }
  function createCell(text, className) {
    const cell = document.createElement("td");
    if (className) cell.className = className;
    cell.textContent = text;
    return cell;
  }
  function appendResult(result) {
    latestResult = result;
    isStale = false;
    $("result-panel").classList.remove("is-stale");
    $("empty-state").hidden = true;
    $("findings-content").hidden = false;
    const status = $("result-status");
    status.textContent = result.verdict;
    status.dataset.verdict = result.decision;
    $("result-summary").textContent = result.decision === "ALLOW"
      ? "The current synthetic row passed the limited example rules. This is not authorization."
      : "The current synthetic row has one or more local findings. Review the reason codes; nothing has been sent or stopped.";
    const body = $("rows-body");
    body.replaceChildren();
    result.rows.forEach((row) => {
      const tr = document.createElement("tr");
      tr.append(
        createCell(row.role === "current" ? "Current" : "Prior sample"),
        createCell(row.record_id),
        createCell(row.normalized_record_id || "—"),
        createCell(money(row.amount_minor_units)),
        createCell(row.decision, "decision " + row.decision.toLowerCase()),
        createCell(row.reason_codes.length ? row.reason_codes.join(", ") : "—")
      );
      body.append(tr);
    });
    const reasons = $("reason-list");
    reasons.replaceChildren();
    const current = result.rows.find((row) => row.role === "current");
    current.reason_codes.forEach((code) => {
      const item = document.createElement("li");
      item.textContent = code;
      reasons.append(item);
    });
    const traceRoot = $("trace-rows");
    traceRoot.replaceChildren();
    result.rows.forEach((row) => {
      const details = document.createElement("details");
      details.open = row.role === "current";
      const summary = document.createElement("summary");
      summary.textContent = (row.role === "current" ? "Current row" : "Prior synthetic row") + " · " + row.record_id;
      details.append(summary);
      const table = document.createElement("table");
      const caption = document.createElement("caption");
      caption.textContent = "Rule evaluation for " + row.record_id;
      const thead = document.createElement("thead");
      const headRow = document.createElement("tr");
      ["Rule", "Outcome", "Reason code"].forEach((label) => {
        const th = document.createElement("th");
        th.scope = "col";
        th.textContent = label;
        headRow.append(th);
      });
      thead.append(headRow);
      const tbody = document.createElement("tbody");
      row.rule_trace.forEach((entry) => {
        const tr = document.createElement("tr");
        tr.append(createCell(entry.rule.replaceAll("_", " ")), createCell(entry.outcome), createCell(entry.reason_code || "—"));
        tbody.append(tr);
      });
      table.append(caption, thead, tbody);
      details.append(table);
      traceRoot.append(details);
    });
    drawExposure(result);
    $("export-json").disabled = false;
    $("result-panel").setAttribute("aria-busy", "false");
  }
  function drawExposure(result) {
    const acceptedPrior = result.exposure_minor_units.accepted_prior;
    const currentMinor = Number(result.exposure_minor_units.current_proposed);
    const threshold = Number(result.caps_minor_units.cumulative_vendor);
    const proposed = acceptedPrior + currentMinor;
    const scale = Math.max(threshold, proposed, 1);
    const priorPercent = Math.min(100, acceptedPrior / scale * 100);
    const currentPercent = Math.min(100 - priorPercent, currentMinor / scale * 100);
    $("bar-prior").style.width = priorPercent + "%";
    const currentBar = $("bar-current");
    currentBar.style.width = currentPercent + "%";
    currentBar.classList.toggle("over", result.reason_codes.includes("ERR_VENDOR_VELOCITY_CAP_EXCEEDED"));
    $("threshold-marker").style.left = Math.min(100, threshold / scale * 100) + "%";
    $("bar-wrap").setAttribute("aria-label", "Accepted prior synthetic rows for this vendor " + money(acceptedPrior) + "; proposed current row " + money(currentMinor) + "; cumulative vendor cap " + money(threshold) + ". This is an example-batch visualization.");
    $("exposure-value").textContent = money(proposed) + " proposed / " + money(threshold) + " cap";
    $("margin-note").textContent = proposed > threshold
      ? money(proposed - threshold) + " above the cumulative cap, based on accepted earlier row(s) for this vendor plus the current proposed amount."
      : money(threshold - proposed) + " below the cumulative cap, based on accepted earlier row(s) for this vendor plus the current proposed amount.";
  }
  function execute() {
    $("input-error").hidden = true;
    try {
      const result = Engine.evaluate({
        vendorId: fields.vendorId.value, recipientId: fields.recipientId.value,
        currentRecordId: fields.currentRecordId.value, previousRecordId: fields.previousRecordId.value,
        previousVendorId: fields.previousVendorId.value, previousRecipientId: fields.previousRecipientId.value,
        currentAmount: fields.currentAmount.value, previousAmount: fields.previousAmount.value || "0.00",
        maxSingle: fields.maxSingle.value, maxCumulative: fields.maxCumulative.value,
        priorRefusal: fields.priorRefusal.checked
      });
      appendResult(result);
    } catch (error) {
      const box = $("input-error");
      box.textContent = error instanceof Error ? error.message : "Input could not be evaluated.";
      box.hidden = false;
      if (latestResult) markStale();
    }
  }
  function exportJson() {
    if (!latestResult || isStale) return;
    const blob = new Blob([JSON.stringify(latestResult, null, 2) + "\n"], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "synthetic-cva-preflight-findings.json";
    link.hidden = true;
    document.body.append(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }
  tabs.forEach((tab, index) => {
    tab.addEventListener("click", () => setScenario(tab.dataset.scenario));
    tab.addEventListener("keydown", (event) => {
      let next = null;
      if (event.key === "ArrowRight" || event.key === "ArrowDown") next = (index + 1) % tabs.length;
      if (event.key === "ArrowLeft" || event.key === "ArrowUp") next = (index - 1 + tabs.length) % tabs.length;
      if (event.key === "Home") next = 0;
      if (event.key === "End") next = tabs.length - 1;
      if (next !== null) { event.preventDefault(); tabs[next].focus(); tabs[next].click(); }
    });
  });
  moneyPairs.forEach(([text, range]) => {
    text.addEventListener("input", () => { syncRangeFromText(text, range); markStale(); });
    range.addEventListener("input", () => { syncTextFromRange(range, text); });
  });
  Object.values(fields).forEach((field) => field.addEventListener("input", markStale));
  $("execute").addEventListener("click", execute);
  $("reset").addEventListener("click", () => setScenario(activeScenario));
  $("export-json").addEventListener("click", exportJson);
  clearResult();
})();
