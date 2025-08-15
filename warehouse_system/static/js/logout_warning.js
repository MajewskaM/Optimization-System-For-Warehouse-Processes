// we need to get csrftoken information to be able to change session attriute (update to 'last_activity')
// session attributes are used in server middleware
function getCookie(name) {
    const match = document.cookie.match('(^|;)\\s*' + name + '\\s*=\\s*([^;]+)');
    // return cookie or null
    return match ? match.pop() : null;
}

const idleWarning = document.getElementById('idle-warning');
let warningShown = false;

// additional defaults (used if banner not present) 
// it should be on each page, it is used in default layout
let lastActivity = Math.floor(Date.now() / 1000);
let logoutDelay = 5 * 60;
let logoutWarning = 60;

// if banner exists use given data attributes
if (idleWarning) {
    logoutDelay = Number(idleWarning.dataset.logoutDelay) || logoutDelay;
    logoutWarning = Number(idleWarning.dataset.logoutWarning) || logoutWarning;
    lastActivity = Number(idleWarning.dataset.lastActivity);
}

// returns the current time in whole seconds
function now() { return Math.floor(Date.now() / 1000); }

// depending on the user idle time show/ or not show the warning due to inactivity
// refresh the browser 
function updateLogoutTime() {
    const idleTime = now() - lastActivity;
    const timeLeft = logoutDelay - idleTime;

    //   console.debug('idleTime', idleTime, 'timeLeft', timeLeft);

    if (timeLeft <= 0) {
        // force a reload so server middleware logs out the user
        window.location.reload();
        return;
    }

    // if time left for a user to log him out is less than threshold for showing warning
    if (timeLeft <= logoutWarning) {
        // if warning element is on page and warning is not already shown
        if (idleWarning && !warningShown) {
        idleWarning.style.display = 'block';
        warningShown = true;
        }
    } 
    // hide warning from page
    else {
        if (idleWarning && warningShown) {
        idleWarning.style.display = 'none';
        warningShown = false;
        }
    }
}

// funciton called on user activity
function pingUpdateActivity(event) {
    try {
        // get current time as a new last_activity time
        lastActivity = now();
        if (idleWarning && warningShown) {
            // hide the warning
            idleWarning.style.display = 'none';
            warningShown = false;
        }

        fetch('/users/update-activity/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')
            },
            credentials: 'same-origin',
            body: JSON.stringify({}),
            keepalive: true
        })
        // update new last_activity
        .then(data => {
            if (data && data.last_activity) {
                lastActivity = Math.floor(Number(data.last_activity));
            }
        })
    } 
    // TODO: catch any error during update activity function or while pinging
    catch (err) {
        console.error('pingUpdateActivity error', err);
    }
}

// add listeners, for scroll do not call preventDefault(), do not wait for JS to run
['click','scroll','mousemove','keydown','touchstart'].forEach(event => {
  const opts = event === 'scroll' ? { passive: true } : false;
  window.addEventListener(event, pingUpdateActivity, opts);
});

// pinging when page becomes visible again (like switching tabs in browser)
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) pingUpdateActivity({type:'visibilitychange'});
});

// check for the changes, each second recalculate remaining time
setInterval(updateLogoutTime, 1000);
updateLogoutTime();