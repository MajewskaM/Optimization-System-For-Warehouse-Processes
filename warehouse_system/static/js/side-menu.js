
// function openNav() {
//     document.getElementById("mySideMenu").style.width = "250px";
// }
// function closeNav() {
//     document.getElementById("mySideMenu").style.width = "0";
// }

const sideMenu = document.getElementById("mySideMenu");
const overlay = document.getElementById("menu-overlay");

function openNav() {
    sideMenu.style.left = "0"; // Bring menu into view
    overlay.style.display = "block"; // Show the overlay
}

function closeNav() {
    sideMenu.style.left = "-250px"; // Hide menu by shifting it left
    overlay.style.display = "none"; // Hide the overlay
}