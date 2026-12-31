// Give a folder to the page's folder chooser (#folder), for the browser tests.
// setInputFiles sets the folder and waits for the "input" event, but Playwright sends both to the browser
// at once. When the event comes first, it waits until its time is over, though the page has the folder
// (seen in WebKit). So the test listens for the event itself, from before the folder is set.
module.exports = async function chooseFolder(page, folder) {
  await page.$eval("#folder", (input) => {
    input.chosen = false;
    input.addEventListener("input", () => { input.chosen = true; }, { once: true });
  });
  await Promise.any([page.setInputFiles("#folder", folder),
    page.waitForFunction(() => document.getElementById("folder").chosen)]);
};
