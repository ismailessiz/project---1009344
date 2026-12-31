// 1. Live search on the statement page: hide rows that do not match
const search = document.querySelector("#search");
if (search) {
    search.addEventListener("input", function () {
        const query = search.value.trim().toLowerCase();
        let visible = 0;
        for (const row of document.querySelectorAll("#transactions tbody tr")) {
            const matches = row.textContent.toLowerCase().includes(query);
            row.hidden = !matches;
            if (matches) {
                visible++;
            }
        }
        document.querySelector("#no-results").hidden = visible > 0;
    });
}

// 2. Show the new balance while typing, and block amounts that are too high.
// This is only for convenience: the server checks everything again.
const moneyForm = document.querySelector("[data-money-form]");
if (moneyForm) {
    const source = moneyForm.querySelector("[data-source]");
    const preview = moneyForm.querySelector("[data-preview]");
    const amountInput = moneyForm.elements["amount"];

    function updatePreview() {
        const balance = Number(source.selectedOptions[0].dataset.balance);
        const cents = Math.round(Number(amountInput.value) * 100);
        // The transfer form has no "action" field, so money always goes out
        const action = moneyForm.elements["action"];
        const isDeposit = action !== undefined && action.value === "deposit";
        const newBalance = isDeposit ? balance + cents : balance - cents;

        amountInput.setCustomValidity(newBalance < 0 ? "Not enough money in this account." : "");
        preview.classList.toggle("out", newBalance < 0);
        if (cents <= 0) {
            preview.textContent = "";
        } else if (newBalance < 0) {
            preview.textContent = "Not enough money in this account.";
        } else {
            preview.textContent = "Balance after: €" +
                (newBalance / 100).toLocaleString("en", { minimumFractionDigits: 2 });
        }
    }

    moneyForm.addEventListener("input", updatePreview);
    updatePreview();
}

// 3. Ask before closing an account
for (const form of document.querySelectorAll("[data-confirm]")) {
    form.addEventListener("submit", function (event) {
        if (!confirm(form.dataset.confirm)) {
            event.preventDefault();
        }
    });
}

// 4. Print button on the statement page
const printButton = document.querySelector("#print");
if (printButton) {
    printButton.addEventListener("click", function () {
        window.print();
    });
}
