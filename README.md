# wow-completionism

**"What should I do in WoW tonight, and on which character?"**

If you have a pile of alts, that's a surprisingly hard question. This script turns your
[Completionism.com](https://completionism.com) data into one readable text report. Use it
as a checklist, or hand it to an AI assistant and plan your next session together.

It's a single Python file with nothing extra to install. It runs on your own computer
and sends your data nowhere.

## What's in the report

- **Sync dates** for each character, so you can spot stale ones, plus any characters you've never synced
- **Reputations**, showing which character is furthest along and which are maxed
- **Meta achievements** still to do: Loremaster, expansion metas, Glory, Pathfinder and the holiday meta
- **Your own notes**, such as which character you've set aside for which grind

Achievement lists come from WoW patch 12.1.7.

This repo has 2 example files if you want to see what will be downloaded / generated.

## What you need

- A [Completionism.com](https://completionism.com) account linked to your Battle.net account
- Python 3.8 or newer
  - **Windows 10/11:** get it from [python.org](https://www.python.org/downloads/) and tick **Add python.exe to PATH** during setup
  - **Linux:** it's usually already installed (check with `python3 --version`)

## Getting started

### 1. Download the script

Click `wow-completionism.py` at the top of this page, then the **Download raw file** button.
Put it in a folder of its own.

### 2. Sync your characters

Log in to [Completionism.com](https://completionism.com) and sync every character you care about.
Anything you've played since its last sync will be out of date until you sync it again.

### 3. Make the export bookmark (one time only)

1. Press **Ctrl + Shift + B** to show your bookmarks bar.
2. Right-click the bar and choose **Add page...** or **Add bookmark...**
3. Name it `Export Completionism JSON`.
4. For the URL, paste this whole line:

```
javascript:(function(){function get(k){return localStorage.getItem(k)||localStorage.getItem(k.charAt(0).toUpperCase()+k.slice(1));}var c=get("characters"),a=null;if(!c){alert("No characters data found. Make sure you are on completionism.com, logged in, and have synced/refreshed your characters.");return;}try{a=JSON.parse(get("account"));}catch(e){}var b=new Blob([JSON.stringify({characters:JSON.parse(c),account:a})],{type:"application/json"}),l=document.createElement("a");l.href=URL.createObjectURL(b);var d=new Date(),p=function(n){return ("0"+n).slice(-2);};l.download="wow-completionism.object-"+d.getFullYear()+p(d.getMonth()+1)+p(d.getDate())+"-"+p(d.getHours())+p(d.getMinutes())+p(d.getSeconds())+".json";document.body.appendChild(l);l.click();setTimeout(function(){URL.revokeObjectURL(l.href);l.remove();},1000);})();
```

5. Save.

A bookmark like this runs a little code on the page you're viewing. This one reads the data
Completionism has stored in your browser and saves it as a file on your computer.

### 4. Export and run

1. While logged in on Completionism.com, click your new bookmark.
   Clicking it again is fine; if your browser asks to allow multiple downloads, choose **Allow**.
2. Move the downloaded file into the same folder as the script. No need to rename it.
3. Open a terminal (or Command Prompt) in that folder and run:

| System  | Command                         |
|---------|---------------------------------|
| Windows | `py wow-completionism.py`       |
| Linux   | `python3 wow-completionism.py`  |

Your report is saved as `wow-completionism.output.txt`. If you have several exports, the newest one is used.

### Options

| Option          | What it does                                     |
|-----------------|--------------------------------------------------|
| `--rep`         | Reputations only                                 |
| `--ach`         | Achievements only (a much smaller file)          |
| `--quiet`, `-q` | Save the report without printing it all          |
| `--help`, `-h`  | Show the full setup instructions                 |

## Using the report with an AI assistant

Attach the `.txt` file to a new chat and say something like:

> Please help me with this report and follow its notes for AI assistants.

Then ask what you actually want to know:

- "Which character should I use to finish this reputation?"
- "What's left for Loremaster, and where do I start?"
- "Plan me a two-hour session."

AI assistants can be wrong or out of date about the game, so double-check anything that would cost you a lot of time.

## Remembering your choices

Create a plain text file named `wow-completionism.conversation-summary-cache.txt` in the same folder.
Whatever you write there is added to the end of every report, for example:

```
My Tauren druid handles all the herbalism reputations.
I'm saving Insane in the Membrane for my rogue.
```

You can also ask your AI assistant for a summary of your plans and paste it in.

## A note on privacy

Your export and reports include your character names, and the report includes your notes file.
Share them only with people and services you're happy to have see that.

## Good to know

- Achievements show done or not done, without partial progress.
- Characters you haven't synced have no progress in the report.
- A newer WoW patch may add achievements this version doesn't list yet.
- This is a fan project, not affiliated with Blizzard or Completionism.com.


## License

Released under [CC0 1.0](LICENSE) (public domain). Written with AI assistance.
World of Warcraft names and game data belong to Blizzard and are not covered.
