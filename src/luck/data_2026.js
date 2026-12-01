// 2026 F1 season through Qatar (22 of 23 rounds). Positions for the top-8 drivers.
// null = DNF/DNS/unclassified for points purposes, "ABS" = did not take part.
const SEASON = { year: 2026, after: "Qatar", done: 22, total: 23, final: false,
  goodLuck: "Antonelli's Suzuka safety car, for example", remaining: "Abu Dhabi (25 points plus) is still to run." };
const DRIVERS = [
  { code: "ANT", name: "Kimi Antonelli", team: "Mercedes", color: "#27F4D2" },
  { code: "VER", name: "Max Verstappen", team: "Red Bull", color: "#3671C6" },
  { code: "RUS", name: "George Russell", team: "Mercedes", color: "#00A19C" },
  { code: "HAM", name: "Lewis Hamilton", team: "Ferrari", color: "#F2A0A0" },
  { code: "NOR", name: "Lando Norris", team: "McLaren", color: "#FF8000" },
  { code: "LEC", name: "Charles Leclerc", team: "Ferrari", color: "#E8002D" },
  { code: "PIA", name: "Oscar Piastri", team: "McLaren", color: "#FFB36B" },
  { code: "HAD", name: "Isack Hadjar", team: "Red Bull", color: "#8FB3F0" },
];

const OFFICIAL = { ANT: 427, VER: 316, RUS: 282, HAM: 275, NOR: 274, LEC: 256, PIA: 182, HAD: 126 };

const RACE_PTS = [25, 18, 15, 12, 10, 8, 6, 4, 2, 1];
const SPRINT_PTS = [8, 7, 6, 5, 4, 3, 2, 1];

// Order of keys: ANT VER RUS HAM NOR LEC PIA HAD
const ROUNDS = [
  { id: "AUS", name: "Australia",   race: [2, 6, 1, 4, 5, 3, null, null] },
  { id: "CHN", name: "China",       race: [1, null, 2, 3, null, 4, null, 8],  sprint: [5, 9, 1, 3, 4, 2, 6, 15] },
  { id: "JPN", name: "Japan",       race: [1, 8, 4, 6, 5, 3, 2, 12] },
  { id: "MIA", name: "Miami",       race: [1, 5, 4, 6, 2, 8, 3, null],        sprint: [6, 5, 4, 7, 1, 3, 2, 9] },
  { id: "CAN", name: "Canada",      race: [1, 3, null, 2, null, 4, 11, 5],    sprint: [3, 7, 1, 6, 2, 5, 4, 21] },
  { id: "MON", name: "Monaco",      race: [1, null, 12, 2, null, null, 4, 3] },
  { id: "BCN", name: "Barcelona",   race: [null, 4, 2, 1, 3, null, 5, 6] },
  { id: "AUT", name: "Austria",     race: [3, 2, 1, 5, 7, 8, 4, 6] },
  { id: "GBR", name: "Britain",     race: [15, null, 2, 3, 4, 1, 11, 5],     sprint: [1, 6, 4, 2, 3, 5, 7, 9] },
  { id: "BEL", name: "Belgium",     race: [1, 3, null, 4, 7, 2, 5, 6] },
  { id: "HUN", name: "Hungary",     race: [3, 2, 7, 5, 1, 4, null, 6] },
  { id: "NED", name: "Netherlands", race: [2, null, 3, 4, 1, 5, 6, "ABS"],   sprint: [4, 6, 1, 7, 3, 2, 5, "ABS"] },
  { id: "ITA", name: "Italy",       race: [1, 3, 2, 6, 4, null, 5, "ABS"] },
  { id: "ESP", name: "Spain (Madring)", race: [1, 2, 5, null, 3, 4, 8, "ABS"] },
  { id: "AZE", name: "Azerbaijan",  race: [5, 2, 1, 6, null, 4, 13, 3] },
  { id: "BHR", name: "Bahrain (Sepang)", race: [2, 1, null, 3, 9, 4, 6, 5] },
  { id: "SGP", name: "Singapore",   race: [3, 1, 9, 6, 4, 2, 5, 10],         sprint: [4, 1, null, 2, 8, 3, 14, null] },
  { id: "USA", name: "United States", race: [1, 3, 8, 4, 5, 2, 7, 6] },
  { id: "MEX", name: "Mexico City", race: [3, 1, 6, 2, 5, 4, 13, 9] },
  { id: "BRA", name: "São Paulo",   race: [5, 2, 4, 9, 1, 8, 6, 3] },
  { id: "LVG", name: "Las Vegas",   race: [4, 1, 9, 7, 2, 10, 3, 15] },
  { id: "QAT", name: "Qatar",       race: [1, 4, 2, 6, 5, 7, 3, 8] },
];

const CATEGORIES = {
  mech:   { label: "Mechanical failure / DNS", on: true },
  hit:    { label: "Taken out or damaged by another driver", on: true },
  team:   { label: "Strategy / pit-wall blunder", on: true },
  sc:     { label: "Safety car / VSC timing", on: true },
  track:  { label: "Debris / track surface", on: true },
  injury: { label: "Injury (missed races)", on: true },
  grid:   { label: "Reliability grid penalties (speculative)", on: false },
};

// anchor = the ACTUAL finishing position the driver would have taken; he is inserted
// directly ahead of whoever actually finished there. Everyone from that spot down
// slides back one place. remove = actual position of a substitute driver who would
// not have raced. order breaks ties when two drivers share an anchor (lower = ahead).
// conf: high / med / low.
const INCIDENTS = [
  // ---------------- Antonelli
  { d: "ANT", r: "BCN", s: "R", anchor: 3, cat: "mech", conf: "med",
    title: "Engine failure while 3rd", note: "Running 3rd and attacking Russell for 2nd with five laps left; damaged his wing in the move and then the engine let go. Classified 16th with no points. Restored to 3rd (behind Russell)." },
  { d: "ANT", r: "LVG", s: "R", anchor: 2, cat: "mech", conf: "high",
    title: "Last-lap power loss from 2nd", note: "Ran 2nd behind Verstappen into the final lap, then suddenly lost power and dropped behind both McLarens to 4th. Restored to 2nd." },
  { d: "ANT", r: "BRA", s: "R", anchor: 2, cat: "mech", conf: "low",
    title: "Suspension problems, two spins", note: "Passed Norris at the start and led, then suspension problems and two spins at Turn 1 (lap 20 and ~24) handed Norris the lead. Wet race, so conservatively restored to 2nd, not the win." },

  // ---------------- Verstappen
  { d: "VER", r: "CHN", s: "R", anchor: 6, cat: "mech", conf: "high",
    title: "ERS coolant failure while 6th", note: "Recovered from 16th after another poor launch and was running 6th behind Bearman when an ERS coolant fault forced him out on lap 45. Restored to 6th." },
  { d: "VER", r: "MON", s: "R", anchor: 2, cat: "mech", conf: "high",
    title: "Power unit failure on lap 1 from P2", note: "Qualified 2nd, power unit problem sent him to the back and he retired at the end of lap 1. At Monaco, track position is everything: restored to 2nd." },
  { d: "VER", r: "AUT", s: "R", anchor: 1, cat: "team", conf: "low",
    title: "Left out 5 laps past the stop window", note: "Red Bull kept him out five laps beyond his planned second stop, which cost track position; he rejoined ~10s behind Russell and finished only 1.6s back. Restored to the win, low confidence." },

  // ---------------- Russell
  { d: "RUS", r: "JPN", s: "R", anchor: 2, cat: "sc", conf: "med",
    title: "Pitted one lap before the safety car", note: "Led the race, pitted on lap 20, and Bearman's crash brought out the safety car a lap later. Antonelli got a free stop and the lead; Russell lost places on the restart and finished 4th. Restored to 2nd." },
  { d: "RUS", r: "CAN", s: "R", anchor: 2, cat: "mech", conf: "high",
    title: "Battery/PU failure while fighting for the lead", note: "Started on pole, was running 2nd and swapping the lead with Antonelli when the battery/power unit failed on lap ~29. Restored to 2nd." },
  { d: "RUS", r: "MON", s: "R", anchor: 5, cat: "team", conf: "med",
    title: "Mercedes served a penalty wrong", note: "The 5s pit-lane speeding penalty was his own (Hamilton and Piastri got the same), but Mercedes served it incorrectly and that turned it into a drive-through. Dropped from ~5th to 12th. Restored to 5th." },
  { d: "RUS", r: "BEL", s: "R", anchor: 5, cat: "hit", conf: "high",
    title: "Taken out by Hamilton on lap 1", note: "Running 5th at Les Combes when Hamilton understeered into him. Stewards found Hamilton wholly responsible. Restored to 5th." },
  { d: "RUS", r: "HUN", s: "R", anchor: 4, cat: "mech", conf: "med",
    title: "Anti-stall at the start", note: "Started 6th (ahead of Antonelli, who finished 3rd), anti-stall dropped him to 21st. Recovered to 7th. Restored to 4th." },
  { d: "RUS", r: "ITA", s: "R", anchor: 1, cat: "team", conf: "med",
    title: "Not pitted under the VSC", note: "Led on lap 20; Mercedes left him out under the VSC while Antonelli pitted and beat him on a tyre offset by 3.9s. Restored to the win." },
  { d: "RUS", r: "BHR", s: "R", anchor: 3, cat: "mech", conf: "high",
    title: "Technical failure while 3rd", note: "Stopped with a technical failure on lap 49 while running 3rd in the wet Sepang race. Restored to 3rd." },
  { d: "RUS", r: "QAT", s: "R", anchor: 1, cat: "track", conf: "high",
    title: "Debris in the floor while leading", note: "Led from pole by 8.5s on lap 18, but he had polystyrene debris (from Lindblad's hit on the braking boards) lodged in his floor. Antonelli passed him in the final stops and won by 31s. Restored to the win." },
  { d: "RUS", r: "SGP", s: "R", anchor: 5, cat: "grid", conf: "med",
    title: "60-place PU grid penalty", note: "Exceeded his power-unit quota and started 19th; finished 9th. Restored to 5th." },

  { d: "RUS", r: "BRA", s: "R", anchor: 3, cat: "grid", conf: "low",
    title: "5-place grid drop for a 6th engine", note: "Qualified 2nd, started 7th after the engine change (his second PU penalty in four races) and finished 4th. Restored to 3rd." },
  // ---------------- Hamilton
  { d: "HAM", r: "MIA", s: "R", anchor: 5, cat: "hit", conf: "low",
    title: "Hit by Colapinto on lap 1", note: "Colapinto hit him at Turn 11, leaving debris on track and a damaged Ferrari (stewards took no action). Finished 6th, 5s behind Verstappen. Restored to 5th, low confidence." },
  { d: "HAM", r: "AUT", s: "R", anchor: 4, cat: "team", conf: "med",
    title: "Ferrari's VSC call came too late", note: "Running 2nd until lap 22. Ferrari called him in just after he passed pit entry during the VSC, so he stopped the next lap with the pit lane closed and was forced onto a three-stop. Restored to 4th." },
  { d: "HAM", r: "ESP", s: "R", anchor: 4, cat: "mech", conf: "high",
    title: "Brake failure on lap 7", note: "Qualified 4th, passed Verstappen at the start, then the brakes failed ('I can barely stop the car') and he retired. Restored to 4th." },
  { d: "HAM", r: "SGP", s: "R", anchor: 3, cat: "team", conf: "high",
    title: "Stayed out on dead softs under the VSC", note: "Ferrari planned to pit him under the second VSC for a podium; he declined and stayed out on worn softs, then fell from 3rd to 6th in the last laps. This is his own call, so it counts as a dumb strategy call, not luck. Restored to 3rd." },
  { d: "HAM", r: "LVG", s: "R", anchor: 6, cat: "hit", conf: "med",
    title: "Spun by Leclerc", note: "Leclerc collided with him and got a 10s penalty; Hamilton spun and dropped to 10th, then recovered to 7th. Restored to 6th." },
  { d: "HAM", r: "BRA", s: "R", anchor: 6, cat: "grid", conf: "low",
    title: "75-place PU grid penalty", note: "Started 20th and finished 9th, one lap down. Restored to 6th." },

  // ---------------- Norris
  { d: "NOR", r: "CHN", s: "R", anchor: 5, order: 2, cat: "mech", conf: "high",
    title: "DNS, power unit electrics", note: "Qualified 6th and failed to start with an electrical PU issue (both McLarens). Restored to 6th, behind Piastri, ahead of Bearman." },
  { d: "NOR", r: "CAN", s: "R", anchor: 3, cat: "team", conf: "med",
    title: "Wrong tyre call, then gearbox failure", note: "Led into Turn 1, but McLaren's intermediate call was wrong and he pitted at the end of lap 1 from the lead to the back. Recovered to ~11th before the gearbox failed on lap 38. Restored to 3rd." },
  { d: "NOR", r: "MON", s: "R", anchor: 8, cat: "mech", conf: "med",
    title: "Battery failure on lap 43", note: "Started 8th and ran around 8th behind Gasly until the battery failed. Restored to 8th." },
  { d: "NOR", r: "AZE", s: "R", anchor: 7, cat: "hit", conf: "med",
    title: "Taken out at the lap-36 restart", note: "Colapinto locked up into Gasly, who was pushed into Norris; Colapinto was penalised. Norris had been running in the lower top ten. Restored to 7th." },
  { d: "NOR", r: "ESP", s: "R", anchor: 1, cat: "sc", conf: "high",
    title: "VSC just after pit entry, then a 7-second stop", note: "Led from pole and was 'the quickest driver on the day' per Antonelli. The VSC came out just after he passed pit entry, he stopped the next lap with the VSC over, and the stop took ~7s. Dropped to P5, recovered to 3rd. Restored to the win." },
  { d: "NOR", r: "BEL", s: "R", anchor: 4, cat: "grid", conf: "low",
    title: "10-place drop for a 4th control electronics unit", note: "Started 13th and finished 7th. Restored to 4th." },

  { d: "NOR", r: "QAT", s: "R", anchor: 3, cat: "mech", conf: "high",
    title: "Clutch failure at the start", note: "Started 3rd; a clutch problem McLaren took full responsibility for dropped him to 6th off the line on a track where you can't pass, and a kerb strike later damaged the car. He believed he had podium pace. Restored to 3rd (ahead of Piastri)." },
  { d: "NOR", r: "USA", s: "R", anchor: 3, cat: "team", conf: "low",
    title: "McLaren's one-stop gamble", note: "McLaren kept him out on an aggressive long stint; Norris was 'praying' for a safety car and the fresher tyres of Verstappen, Leclerc and Hamilton knocked him off the podium. A deliberate gamble rather than a blunder. Restored to 3rd, low confidence." },
  { d: "NOR", r: "MIA", s: "R", anchor: 1, cat: "team", conf: "low",
    title: "Undercut by Antonelli in the stops", note: "Led after the restart, then lost the win to Antonelli's earlier stop; Norris said McLaren could have fought better for it. Finished 3.3s behind. Restored to the win, low confidence." },
  { d: "NOR", r: "BEL", s: "R", anchor: 6, cat: "sc", conf: "low",
    title: "VSC timing and a sticky rear wheel", note: "Led on an alternate strategy at half distance; the second VSC came too early for him and a left-rear wheel problem at his stop dropped him to 8th. Recovered to 7th. Restored to 6th." },
  // ---------------- Leclerc
  { d: "LEC", r: "MON", s: "R", anchor: 3, cat: "mech", conf: "high",
    title: "Brake failure / broken track surface while 3rd", note: "Running 3rd at the safety-car restart when he crashed at Turn 19, the same corner where the newly resurfaced track was breaking up. Leclerc himself blamed the brakes. Either way, it wasn't his error. Restored to 3rd." },
  { d: "LEC", r: "BCN", s: "R", anchor: 5, cat: "mech", conf: "med",
    title: "Hydraulics/power-steering failure", note: "Started 10th, was into the top six by lap 6 and ahead of Piastri when it failed. Restored to 5th." },
  { d: "LEC", r: "ITA", s: "R", anchor: 4, cat: "track", conf: "low",
    title: "Drain grate spin on lap 1", note: "Ran over a drainage grate at the Parabolica, spun and hit the barrier while running around 4th. Debatable whether that counts as luck. Restored to 4th, low confidence." },

  { d: "LEC", r: "QAT", s: "R", anchor: 6, order: 1, cat: "team", conf: "high",
    title: "10-second front-right wheel change", note: "A slow front-right change on lap 16 cost almost 10 seconds and dropped him to 10th. He recovered to finish 0.5s behind Hamilton and was told to hold position. Restored to 6th, ahead of Hamilton." },
  // ---------------- Piastri
  { d: "PIA", r: "AUS", s: "R", anchor: 5, order: 2, cat: "mech", conf: "med",
    title: "Reconnaissance-lap crash from a power surge", note: "Qualified 5th and crashed on the way to the grid after an unexpected power surge. Restored to 6th (behind Hadjar, ahead of Norris)." },
  { d: "PIA", r: "CHN", s: "R", anchor: 5, order: 1, cat: "mech", conf: "high",
    title: "DNS, power unit electrics", note: "Qualified 5th and failed to start. Restored to 5th." },
  { d: "PIA", r: "CAN", s: "R", anchor: 6, cat: "team", conf: "low",
    title: "McLaren's intermediate-tyre call", note: "Pitted from 4th at the end of lap 1 because McLaren's intermediate call was wrong. His later collision with Albon (10s penalty) was his own fault, so this is restored conservatively to 6th only." },
  { d: "PIA", r: "GBR", s: "R", anchor: 6, cat: "hit", conf: "med",
    title: "Sandwiched by the Racing Bulls on lap 1", note: "Broken front wing at Brooklands after contact with Lawson ('I got sandwiched'), pitted at the end of lap 1, finished 11th. Restored to 6th." },
  { d: "PIA", r: "HUN", s: "R", anchor: 2, cat: "mech", conf: "high",
    title: "Gearbox failure on lap 56 while 2nd", note: "Led the first half and was running 2nd behind Norris when the gearbox failed. His earlier contact with Sainz is NOT counted, because he'd already lost the lead on pace. Restored to 2nd." },
  { d: "PIA", r: "SGP", s: "S", anchor: 5, cat: "hit", conf: "med",
    title: "Spun by Norris on the sprint's last lap", note: "Norris dived up the inside at Turn 5 on the final lap; both spun and Piastri retired. No penalty. Restored to sprint P5." },

  // ---------------- Hadjar
  { d: "HAD", r: "BHR", s: "R", anchor: 3, order: 2, cat: "mech", conf: "high",
    title: "Battery failure from a podium place", note: "Charged up from 8th on the grid into a podium position at Sepang, then a late battery problem let Hamilton and Leclerc through. Finished 5th. Restored to 3rd (4th if Russell's failure is undone too)." },
  { d: "HAD", r: "SGP", s: "R", anchor: 6, cat: "mech", conf: "med",
    title: "Gearbox failure in qualifying, then a pit-lane start", note: "PU failure in the sprint, then the gearbox failed in qualifying so he set no time; the PU change put him in the pit lane. Red Bull had the fastest car that weekend (Verstappen pole and win) and he still got 10th. Restored to 6th." },
  { d: "HAD", r: "JPN", s: "R", anchor: 8, cat: "sc", conf: "med",
    title: "Pitted just before the safety car", note: "Ran a comfortable 8th, pitted one lap before Bearman's crash brought out the safety car and fell to 11th; finished 12th. Same safety car as Russell's. Restored to 8th." },
  { d: "HAD", r: "USA", s: "R", anchor: 5, cat: "team", conf: "low",
    title: "Wrong throttle map", note: "Started 3rd and ran in the top three, but the team ran an incorrect throttle mapping (and ordered him to let Verstappen by, which isn't counted). Fell to 6th. Restored to 5th, low confidence." },
  { d: "HAD", r: "QAT", s: "R", anchor: 6, order: 2, cat: "mech", conf: "low",
    title: "Damaged car", note: "Qualified 5th, ran in the top six, then his Red Bull was damaged (cause not reported) and Verstappen was a second a lap faster afterwards. Finished 8th. Restored to 6th, low confidence." },
  { d: "HAD", r: "AUS", s: "R", anchor: 5, order: 1, cat: "mech", conf: "high",
    title: "Engine failure from P3 on the grid", note: "Qualified 3rd on his Red Bull debut and retired on lap 10. Restored to 5th." },
  { d: "HAD", r: "CAN", s: "S", anchor: 8, cat: "mech", conf: "med",
    title: "Engine issue in the sprint", note: "Started 8th, pitted with an engine problem and finished three laps down. Restored to sprint P8." },
  { d: "HAD", r: "NED", s: "R", anchor: 6, remove: 7, cat: "injury", conf: "med",
    title: "Missed race: wrist injury", note: "Missed Zandvoort, Monza and Madrid with a wrist injury. His stand-in Lawson finished 7th here; Hadjar is given 6th (his usual level), ahead of Piastri." },
  { d: "HAD", r: "ITA", s: "R", anchor: 6, cat: "injury", conf: "med",
    title: "Missed race: wrist injury", note: "Stand-in Lawson finished outside the top 10 here. Hadjar given 6th, ahead of Hamilton." },
  { d: "HAD", r: "ESP", s: "R", anchor: 7, remove: 6, cat: "injury", conf: "med",
    title: "Missed race: wrist injury", note: "Stand-in Lawson finished 6th in the Red Bull; Hadjar given that 6th." },
  { d: "HAD", r: "MEX", s: "R", anchor: 7, cat: "hit", conf: "med",
    title: "Spun by Russell on lap 1", note: "Started 7th, Russell's contact (Russell penalised) spun him and damaged the car. Recovered to 9th. Restored to 7th." },
  { d: "HAD", r: "LVG", s: "R", anchor: 5, cat: "mech", conf: "low",
    title: "Power loss and broken wing while top five", note: "Ran 3rd early and was in the top five when he lost power and broke the front wing on lap 25 ('I have no power there'). Rejoined 19th. The cause isn't fully clear. Restored to 5th, low confidence." },
  { d: "HAD", r: "BEL", s: "R", anchor: 5, order: 2, cat: "grid", conf: "low",
    title: "30-place drop for a 5th engine", note: "Started 21st, recovered to 6th. Restored to 5th." },
];

// Notable incidents deliberately NOT counted, with why.
const EXCLUDED = [
  { d: "ANT", r: "GBR", why: "Broken wheel shield while 2nd. Mercedes blamed his aggressive kerb use at Copse, so it's self-inflicted." },
  { d: "ANT", r: "AZE", why: "Qualifying crash in Q1 (his error) put him 16th." },
  { d: "VER", r: "GBR", why: "Lost the rear at Stowe on his own." },
  { d: "VER", r: "NED", why: "Crashed on lap 1 on the damp painted line; he accepted responsibility and no fault was found." },
  { d: "VER", r: "MIA", why: "Locked up into Turn 1 and spun himself." },
  { d: "RUS", r: "LVG", why: "Locked up into the barrier while trying to pass Antonelli: driver error." },
  { d: "RUS", r: "SGP", why: "Sprint: spun on the slippery white line on lap 2; his own error." },
  { d: "RUS", r: "USA", why: "5s penalty for leaving the track vs Piastri on lap 1; stewards' call against him." },
  { d: "RUS", r: "MEX", why: "Penalised for spinning Hadjar (counted as Hadjar's bad luck instead)." },
  { d: "HAM", r: "BEL", why: "He caused the Russell collision." },
  { d: "HAM", r: "GBR", why: "False start penalty." },
  { d: "LEC", r: "MIA", why: "Spun into the wall on the last lap, then penalised for driving a damaged car off track." },
  { d: "LEC", r: "MEX", why: "The Ferrari 1-2 thrown away was a fight between the two Ferraris; Leclerc was penalised." },
  { d: "NOR", r: "SGP", why: "Sprint: he caused the contact with Piastri." },
  { d: "NOR", r: "BHR", why: "Started on slicks and stayed out: his own gamble." },
  { d: "PIA", r: "HUN", why: "Contact with Sainz under blue flags: not counted, because he'd already lost the lead on pace." },
  { d: "PIA", r: "AZE", why: "Locked up from 3rd to 15th on his own." },
  { d: "PIA", r: "MEX", why: "Penalised for causing the collision with Lindblad." },
  { d: "HAD", r: "MIA", why: "Hit the wall himself, after starting from the pit lane because of the team's floor DSQ." },
  { d: "HAD", r: "AZE", why: "Red Bull told him to stay behind Verstappen even though he was faster on softs. That's team orders, not luck (he still got 3rd)." },
  { d: "HAD", r: "USA", why: "The order to let Verstappen past (only the wrong throttle map is counted)." },
  { d: "HAD", r: "CHN", why: "Sprint: hit by Antonelli (who was penalised), but starting 10th he wasn't likely to score sprint points anyway." },
  { d: "RUS", r: "MEX", why: "Battery deployment shortage into Turn 1 cost him a run at the lead. Real, but too small to restore." },
  { d: "HAM", r: "QAT", why: "Dashboard fault meant he missed the VSC restart and lost a place to Leclerc. Already covered by restoring Leclerc's pit stop." },
  { d: "NOR", r: "AUS", why: "Ran over Antonelli's fallen cooling part in qualifying and damaged his endplate. Negligible effect." },
  { d: "HAD", r: "CAN", why: "Race: penalties for weaving and yellow flags (still finished 5th)." },
];

if (typeof module !== "undefined") module.exports = { DRIVERS, OFFICIAL, RACE_PTS, SPRINT_PTS, ROUNDS, CATEGORIES, INCIDENTS, EXCLUDED };
