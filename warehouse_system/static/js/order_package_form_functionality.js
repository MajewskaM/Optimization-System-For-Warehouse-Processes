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
            let index = 0;
        
            forms.forEach((form) => {
                const idInput = form.querySelector(`input[name$="-id"]`);
                const isExisting = idInput && idInput.value !== "";
        
                // Re-index only if the form is not marked for deletion
                const isMarkedDeleted = form.querySelector('input[name$="-DELETE"]')?.checked;
        
                if (!isExisting && !isMarkedDeleted) {
                    const elements = form.querySelectorAll("input, select, textarea, label");
                    elements.forEach((el) => {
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
                }
        
                index++;
            });
        
            totalForms.value = forms.length;
        }

        function hideError() {
            errorDiv.style.display = "none";
        }

        //Function to get all alredy selected options of packages added to order or where quantity of package = 0
        function getDisabledPackagesAndSelected() {
            const allOptions = formsetDiv.querySelectorAll(`select[name$="package"] option`);
            const outOfStock = new Set();
            const selectedPackages = new Set();
        
            //Check if quantity of package in stock = 0
            allOptions.forEach(option => {
                const text = option.textContent;
                const match = text.match(/\(In Stock:\s*(\d+)\)/i);
        
                if (match && Number(match[1]) === 0 && option.value) {
                    outOfStock.add(option.value);
                }
            });
        
            //Check if package already selected in order
            const selects = formsetDiv.querySelectorAll(`.form-row:not([style*="display: none"]) select[name$="package"]`);
            selects.forEach(select => {
                if (select.value) {
                    selectedPackages.add(select.value);
                }
            });
        
            return {outOfStock, selectedPackages};
        }

        function updateSelectOptions() {
            const {outOfStock, selectedPackages} = getDisabledPackagesAndSelected();

            const selects = formsetDiv.querySelectorAll(`select[name$="package"]`);
            selects.forEach(select => {
                const currentVal = select.value;
                const options = Array.from(select.options);

                options.forEach(option => {
                    if (option.value === "") return;
                    
                    const isOutOfStock = outOfStock.has(option.value);
                    const isAlreadySelected = selectedPackages.has(option.value) && option.value !== currentVal;
                    option.disabled = isOutOfStock || isAlreadySelected;
                });
            });
        }


        formsetDiv.addEventListener("change", function (e) {
            if (e.target.matches(`select[name$="package"]`)) {
                updateSelectOptions();
            }
        });

        //Remove form by clicking "Remove"
        formsetDiv.addEventListener("click", function (event) {
            if (event.target.classList.contains("remove-form")) {
                hideError();
                
                const forms = formsetDiv.querySelectorAll(".form-row");
                const visibleForms = Array.from(formsetDiv.querySelectorAll(".form-row")).filter(row => row.style.display !== "none");
                if (visibleForms.length > 1) {
                    const formRow = event.target.closest(".form-row");
                    const deleteInput = formRow.querySelector('input[type="checkbox"][name$="-DELETE"]');
                    if (deleteInput) {
                        deleteInput.checked = true;
                        formRow.style.display = "none";
                    }
                    updateAllForms();
                    updateSelectOptions();
                } else {
                    errorDiv.innerText = "You cannot remove all packages. At least one package is required.";
                    errorDiv.style.display = "block";
                }
        
                updateAllForms();
                updateSelectOptions();
            }
        });

        //Submit the form
        formElement.addEventListener("submit", function (e) {
            e.preventDefault();

            const forms = formsetDiv.querySelectorAll(".form-row");
            const invalidForms = [];
            let validForms = 0;
        
            forms.forEach((form) => {
                const packageInput = form.querySelector(`[name^="${prefix}"][name$="package"]`);
                const isPackageEmpty = !packageInput || packageInput.value.trim() === "";
                if (isPackageEmpty) {
                    invalidForms.push(form);
                } else {
                    validForms++;
                }
            });
        
            if (validForms === 0) {
                e.preventDefault();
                errorDiv.innerText = "Please select a package for each item.";
                errorDiv.style.display = "block";
                return;
            }
        
            invalidForms.forEach(form => {
                const deleteInput = form.querySelector('input[type="checkbox"][name$="-DELETE"]');
                if (deleteInput) deleteInput.checked = true;
                form.style.display = "none";
            });
        
            updateAllForms();

            if (formElement.checkValidity()) {
                formElement.submit();
            } else {
                formElement.reportValidity();
            }
        });

        updateSelectOptions();

        //Select2 <- using jQuery plugin
        function bindSelect2Events() {
            $('.select-package').on('select2:select select2:unselect', function () {
                updateSelectOptions();
            });
        }

        function applySelect2() {
            $('.select-package').select2({
                placeholder: 'Select a package',
                allowClear: true
            });
            bindSelect2Events();
        }
        applySelect2();

        //Adding new package to order (by clicking "Add another package")
        addFormButton.addEventListener("click", function () {
            hideError();
        
            $('.select-package').select2('destroy');
        
            const visibleForms = Array.from(formsetDiv.querySelectorAll(".form-row")).filter(form => form.style.display !== "none");
            const lastForm = visibleForms[visibleForms.length - 1];
            const newForm = lastForm.cloneNode(true);
        
            // Clear inputs and reset DELETE
            newForm.querySelectorAll("input, select, textarea").forEach(el => el.value = "");
            const deleteInput = newForm.querySelector('input[type="checkbox"][name$="-DELETE"]');
            if (deleteInput) {
                deleteInput.checked = false;
            }
        
            newForm.querySelectorAll('.select2-container').forEach(el => el.remove());
        
            formsetDiv.appendChild(newForm);
        
            updateAllForms();
            updateSelectOptions();
        
            applySelect2();
        });
    });