// Give a folder to the page's folder chooser (#folder), for the browser tests.
// setInputFiles sets the folder and waits for the "input" event, but Playwright sends both to the browser
// at once. When the event comes first, it waits until its time is over, though the page has the folder
// (seen in WebKit). So the test listens itself, from before the folder is set, for "change": the page reads
// the folder at this event, which comes after "input". An error of setInputFiles ends the wait at once;
// one that comes after the page has the folder is of no interest.
module.exports = async function chooseFolder(page, folder) {
  await page.$eval("#folder", (input) => {
    input.chosen = false;
    input.addEventListener("change", () => { input.chosen = true; }, { once: true });
  });
  const has = page.waitForFunction(() => document.getElementById("folder").chosen);
  const set = page.setInputFiles("#folder", folder).then(() => has);
  for (const wait of [has, set]) wait.catch(() => {});      // told by the race, or not at all
  await Promise.race([has, set]);
};
