    document.addEventListener("DOMContentLoaded", function () {
        const formsetDiv = document.getElementById("formset");
        const addFormButton = document.getElementById("add-form");
        const totalForms = document.querySelector(`#id_${formsetDiv.dataset.prefix}-TOTAL_FORMS`);
        const prefix = formsetDiv.dataset.prefix;
        const errorDiv = document.getElementById("form-error");
        const formElement = formsetDiv.closest("form");

        //Function to update indexes and names/ids
        function updateAllForms() {
            const allForms = formsetDiv.querySelectorAll(".three-col");
            const totalFormsInput = document.querySelector(`#id_${prefix}-TOTAL_FORMS`);
            totalFormsInput.value = allForms.length;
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
            const selects = formsetDiv.querySelectorAll(`.three-col:not([style*="display: none"]) select[name$="package"]`);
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
        
                const forms = formsetDiv.querySelectorAll(".three-col");
                const visibleForms = Array.from(forms).filter(row => row.style.display !== "none");
        
                if (visibleForms.length > 1) {
                    const formRow = event.target.closest(".three-col");
                    const deleteInput = formRow.querySelector('input[type="checkbox"][name$="-DELETE"]');
        
                    if (deleteInput) {
                        deleteInput.checked = true;
                        formRow.style.display = "none";
                        formRow.querySelectorAll('input, select, textarea').forEach(el => { el.disabled = true; });
                    }
        
                    updateAllForms();
                    updateSelectOptions();
                } else {
                    errorDiv.innerText = "You cannot remove all packages. At least one package is required.";
                    errorDiv.style.display = "block";
                }
            }
        });

        //Submit the form
        formElement.addEventListener("submit", function (e) {
            // e.preventDefault();

            const forms = formsetDiv.querySelectorAll(".three-col");
            const invalidForms = [];
            let validForms = 0;
        
            forms.forEach((form) => {
                if (form.style.display === "none") return;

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

            // if (formElement.checkValidity()) {
            //     formElement.submit();
            // } else {
            //     formElement.reportValidity();
            // }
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
        
            const forms = formsetDiv.querySelectorAll(".three-col");
            const totalFormsInput = document.querySelector(`#id_${prefix}-TOTAL_FORMS`);
            const totalForms = parseInt(totalFormsInput.value, 10);
        
            const newForm = forms[0].cloneNode(true);

            const regex = new RegExp(`${prefix}-\\d+-`, "g");
            newForm.innerHTML = newForm.innerHTML.replace(regex, `${prefix}-${totalForms}-`);
        
            newForm.querySelectorAll("input, select, textarea").forEach(el => {
                
                if (el.type === "checkbox") {
                    el.checked = false;
                } else if (el.tagName.toLowerCase() === "select") {
                    el.selectedIndex = 0;
                } else {
                    el.value = "";
                }
            });

            const hiddenIdInput = newForm.querySelector('input[name$="-id"]');
            if (hiddenIdInput) hiddenIdInput.remove();
        
        
            newForm.style.display = "";

            formsetDiv.appendChild(newForm);
        
            totalFormsInput.value = totalForms + 1;
        
            applySelect2();
            $(newForm).find('.select-package').val(null).trigger('change');
            
            updateSelectOptions();
            // applySelect2();
        });
    });