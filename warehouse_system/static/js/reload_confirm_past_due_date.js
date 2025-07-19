document.addEventListener("DOMContentLoaded", function () {
    const dueDateInput = document.getElementById("id_due_date");
    const confirmContainer = document.getElementById("confirm-container");

    function checkDate() {
        const today = new Date().toISOString().split("T")[0];
        const selected = dueDateInput.value;

        if (selected && selected < today) {
            confirmContainer.style.display = "block";
        } else {
            confirmContainer.style.display = "none";
        }
    }

    checkDate(); // on load
    dueDateInput.addEventListener("change", checkDate); // on change
});
