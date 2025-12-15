document.addEventListener("DOMContentLoaded", function() {
    const fileInput = document.getElementById("id_profile_picture");
    const form = fileInput.closest("form");

    fileInput.addEventListener("change", function() {
        if (fileInput.files.length > 0) {
            form.submit();
        }
    });
});