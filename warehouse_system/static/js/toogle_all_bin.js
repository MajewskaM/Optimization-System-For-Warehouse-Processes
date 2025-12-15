// select all checkboxes
function toggleAll(source) {
    const checkboxes = document.querySelectorAll('input[name="selected_objects"]');
    checkboxes.forEach(function(checkbox) {
        checkbox.checked = source.checked;
    });
}

// auto-uncheck select all button when a user unchecks one row
document.querySelectorAll('input[name="selected_objects"]').forEach(function(checkbox) {
    checkbox.addEventListener('change', function() {
        const allChecked = document.querySelectorAll('input[name="selected_objects"]:checked').length === document.querySelectorAll('input[name="selected_objects"]').length;
        document.getElementById('select-all').checked = allChecked;
    });
});
