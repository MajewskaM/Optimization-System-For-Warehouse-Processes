function openModal() {
    document.getElementById("filterModal").style.display = "block";
}
function closeModal() {
    document.getElementById("filterModal").style.display = "none";
}

window.onclick = function(event) {
    const modal = document.getElementById("filterModal");
    if (event.target === modal) {
        closeModal();
    }
};

function openPasswordModal() {
    document.getElementById("passwordModal").style.display = "block";
}
function closePasswordModal() {
    document.getElementById("passwordModal").style.display = "none";
}
window.onclick = function(event) {
    const passwordModal = document.getElementById("passwordModal");
    if (event.target === passwordModal) {
        closePasswordModal();
    }
};