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

    //Function to get all alredy selected options of packages added to order
    function getSelectedPackages() {
        const packagesSelected = formsetDiv.querySelectorAll(`select[name$="package"]`);
        const selected = new Set();
        packagesSelected.forEach(select => {
            if (select.value) {
                selected.add(select.value);
            }
        });
        return selected;
    }

    function updateSelectOptions() {
        const selected = getSelectedPackages();
        //get all rows of packages added to order
        const packagesSelected = formsetDiv.querySelectorAll(`select[name$="package"]`);

        packagesSelected.forEach(select => {
            const currentVal = select.value;
            const options = Array.from(select.options);

            options.forEach(option => {
                if (option.value === "") return;
                if (option.value === currentVal) {
                    option.disabled = false;
                } else if (selected.has(option.value)) {
                    option.disabled = true;
                } else {
                    option.disabled = false;
                }
            });
        });
    }

    
    formsetDiv.addEventListener("change", function (e) {
        if (e.target.matches(`select[name$="package"]`)) {
            updateSelectOptions();
        }
    });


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
        updateSelectOptions();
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

        updateSelectOptions();
    });

    //While submitting remove invalid rows, then submit
    formElement.addEventListener("submit", function (e) {
        const forms = formsetDiv.querySelectorAll(".form-row");
        const invalidForms = [];
        let validForms = 0;
    
        forms.forEach((form) => {
            const packageInput = form.querySelector(`[name^="${prefix}"][name$="package"]`);
            //const quantityInput = form.querySelector(`[name^="${prefix}"][name$="quantity"]`);
    
            const isPackageEmpty = !packageInput || packageInput.value.trim() === "";
            //const isQuantityEmpty = !quantityInput || quantityInput.value.trim() === "";
            
            //TODO: when field for quantity empty -> delete row or print error?
            if (isPackageEmpty) { //|| isQuantityEmpty
                invalidForms.push(form);
            } else {
                validForms++;
            }
        });
    
        if (validForms === 0) {
            e.preventDefault();
            errorDiv.style.display = "block";
        } else {
            invalidForms.forEach(form => form.remove());
            updateAllForms();
        }
    });

    updateSelectOptions();
});
