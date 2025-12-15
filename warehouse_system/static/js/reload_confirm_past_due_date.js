document.addEventListener("DOMContentLoaded", function () {
    rehideDeletedForms()
    const dueDateInput = document.getElementById("id_due_date");
    const confirmContainer = document.getElementById("confirm-container");

    function rehideDeletedForms() {
        const formsetDiv = document.getElementById("formset");
        const forms = formsetDiv.querySelectorAll(".form-row");
        forms.forEach(form => {
            const deleteCheckbox = form.querySelector('input[type="checkbox"][name$="-DELETE"]');
            if (deleteCheckbox && deleteCheckbox.checked) {
                form.style.display = "none";
            } else {
                form.style.display = "";
            }
        });
    }

    function checkDate() {
        const today = new Date().toISOString().split("T")[0];
        const selected = dueDateInput.value;

        if (selected && selected < today) {
            confirmContainer.style.display = "block";
        } else {
            confirmContainer.style.display = "none";
        }

        rehideDeletedForms()
    }
    // on load
    checkDate();
    // on change
    dueDateInput.addEventListener("change", checkDate);
});
