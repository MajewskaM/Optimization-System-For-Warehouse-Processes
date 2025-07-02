document.addEventListener("DOMContentLoaded", function () {
    const formsetDiv = document.getElementById("formset");
    const addFormButton = document.getElementById("add-form");
    const totalForms = document.querySelector(`#id_${formsetDiv.dataset.prefix}-TOTAL_FORMS`);
    const prefix = formsetDiv.dataset.prefix;
    const errorDiv = document.getElementById("form-error");
    const formElement = formsetDiv.closest("form");

    //Function to update indexes and names/ids
    function updateAllForms() {
        const forms = formsetDiv.querySelectorAll(".form-row");
        forms.forEach((form, index) => {
            const inputs = form.querySelectorAll("input, select, textarea");
            inputs.forEach((el) => {
                if (el.name) {
                    el.name = el.name.replace(new RegExp(`${prefix}-\\d+-`), `${prefix}-${index}-`);
                }
                if (el.id) {
                    el.id = el.id.replace(new RegExp(`${prefix}-\\d+-`), `${prefix}-${index}-`);
                }
                if (el.htmlFor) {
                    el.htmlFor = el.htmlFor.replace(new RegExp(`${prefix}-\\d+-`), `${prefix}-${index}-`);
                }
            });
        });
        totalForms.value = formsetDiv.querySelectorAll(".form-row").length;
    }

    function hideError() {
        errorDiv.style.display = "none";
    }

    //Add another form by clicking "Add another package"
    addFormButton.addEventListener("click", function () {
        hideError();
        const lastForm = formsetDiv.querySelector(".form-row:last-child");
        const newForm = lastForm.cloneNode(true);

        newForm.querySelectorAll("input, select, textarea").forEach((el) => {
            el.value = "";
        });

        formsetDiv.appendChild(newForm);
        updateAllForms();
    });

    //Remove form by clicking "Remove"
    formsetDiv.addEventListener("click", function (event) {
        if (event.target.classList.contains("remove-form")) {
            hideError();
            const forms = formsetDiv.querySelectorAll(".form-row");
            if (forms.length > 1) {
                event.target.closest(".form-row").remove();
                updateAllForms();
            } else {
                errorDiv.style.display = "block";
            }
        }
    });

    //While submitting remove invalid rows, then submit
    formElement.addEventListener("submit", function (e) {
        const forms = formsetDiv.querySelectorAll(".form-row");
        const invalidForms = [];
        let validForms = 0;
    
        forms.forEach((form) => {
            const packageInput = form.querySelector(`[name^="${prefix}"][name$="package"]`);
            const quantityInput = form.querySelector(`[name^="${prefix}"][name$="quantity"]`);
    
            const isPackageEmpty = !packageInput || packageInput.value.trim() === "";
            const isQuantityEmpty = !quantityInput || quantityInput.value.trim() === "";
            
            // TODO: add error next to quantity 0 instead of removing 
            if (isPackageEmpty || isQuantityEmpty) { 
                invalidForms.push(form);
            } else {
                validForms++;
            }
        });
    
        if (validForms === 0) {
            e.preventDefault();
            errorDiv.textContent = "At least one valid package with quantity is required.";
            errorDiv.style.display = "block";
        } else {
            invalidForms.forEach(form => form.remove());
            updateAllForms();
        }
    });
});
