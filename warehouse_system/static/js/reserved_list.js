function openReservedPopup(id) {
    document.getElementById("reserved-popup-" + id).classList.remove("hidden");
}

function closeReservedPopup(id) {
    document.getElementById("reserved-popup-" + id).classList.add("hidden");
}