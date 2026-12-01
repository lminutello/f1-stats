// 2025 F1 season, complete (24 rounds, 6 sprints). Positions for the top-8 drivers.
// Official classification (DSQs and post-race penalties applied); cross-checked: every total matches the final standings.
// null = DNF/DNS/DSQ/unclassified, "ABS" = did not take part.
const SEASON = { year: 2025, after: "Abu Dhabi", done: 24, total: 24, final: true,
  goodLuck: "Verstappen's Qatar win after McLaren didn't pit, for example", remaining: "" };
const DRIVERS = [
  { code: "NOR", name: "Lando Norris", team: "McLaren", color: "#FF8000" },
  { code: "VER", name: "Max Verstappen", team: "Red Bull", color: "#3671C6" },
  { code: "PIA", name: "Oscar Piastri", team: "McLaren", color: "#FFB36B" },
  { code: "RUS", name: "George Russell", team: "Mercedes", color: "#00A19C" },
  { code: "LEC", name: "Charles Leclerc", team: "Ferrari", color: "#E8002D" },
  { code: "HAM", name: "Lewis Hamilton", team: "Ferrari", color: "#F2A0A0" },
  { code: "ANT", name: "Kimi Antonelli", team: "Mercedes", color: "#27F4D2" },
  { code: "ALB", name: "Alex Albon", team: "Williams", color: "#64C4FF" },
];

const OFFICIAL = { NOR: 423, VER: 421, PIA: 410, RUS: 319, LEC: 242, HAM: 156, ANT: 150, ALB: 73 };

const RACE_PTS = [25, 18, 15, 12, 10, 8, 6, 4, 2, 1];
const SPRINT_PTS = [8, 7, 6, 5, 4, 3, 2, 1];

// Order of keys: NOR VER PIA RUS LEC HAM ANT ALB
const ROUNDS = [
  { id: "AUS", name: "Australia",     race: [1, 2, 9, 3, 8, 10, 4, 5] },
  { id: "CHN", name: "China",         race: [2, 4, 1, 3, null, null, 6, 7],      sprint: [8, 3, 2, 4, 5, 1, 7, 11] },
  { id: "JPN", name: "Japan",         race: [2, 1, 3, 5, 4, 7, 6, 9] },
  { id: "BHR", name: "Bahrain",       race: [3, 6, 1, 2, 4, 5, 11, 12] },
  { id: "SAU", name: "Saudi Arabia",  race: [4, 2, 1, 5, 3, 7, 6, 9] },
  { id: "MIA", name: "Miami",         race: [2, 4, 1, 3, 7, 8, 6, 5],            sprint: [1, 17, 2, 4, null, 3, 7, 9] },
  { id: "EMI", name: "Emilia Romagna", race: [2, 1, 3, 7, 6, 4, null, 5] },
  { id: "MON", name: "Monaco",        race: [1, 4, 3, 11, 2, 5, 18, 9] },
  { id: "ESP", name: "Spain",         race: [2, 10, 1, 4, 3, 6, null, null] },
  { id: "CAN", name: "Canada",        race: [18, 2, 4, 1, 5, 6, 3, null] },
  { id: "AUT", name: "Austria",       race: [1, null, 2, 5, 3, 4, null, null] },
  { id: "GBR", name: "Britain",       race: [1, 5, 2, 10, 14, 4, null, 8] },
  { id: "BEL", name: "Belgium",       race: [2, 4, 1, 5, 3, 7, 16, 6],           sprint: [3, 1, 2, 12, 4, 15, 17, 16] },
  { id: "HUN", name: "Hungary",       race: [1, 9, 2, 3, 4, 12, 10, 15] },
  { id: "NED", name: "Netherlands",   race: [18, 2, 1, 4, null, null, 16, 5] },
  { id: "ITA", name: "Italy",         race: [2, 1, 3, 5, 4, 6, 9, 7] },
  { id: "AZE", name: "Azerbaijan",    race: [7, 1, null, 2, 9, 8, 4, 13] },
  { id: "SGP", name: "Singapore",     race: [3, 2, 4, 1, 6, 8, 5, 14] },
  { id: "USA", name: "United States", race: [2, 1, 5, 6, 3, 4, 13, 14],         sprint: [null, 1, null, 2, 5, 4, 8, 6] },
  { id: "MEX", name: "Mexico City",   race: [1, 3, 5, 7, 2, 8, 6, 12] },
  { id: "BRA", name: "São Paulo",     race: [1, 3, 5, 4, null, null, 2, 11],     sprint: [1, 4, null, 3, 5, 7, 2, 17] },
  { id: "LVG", name: "Las Vegas",     race: [null, 1, null, 2, 4, 8, 3, null] },
  { id: "QAT", name: "Qatar",         race: [4, 1, 2, 6, 8, 12, 5, 11],          sprint: [3, 4, 1, 2, 13, 17, 6, 10] },
  { id: "ABU", name: "Abu Dhabi",     race: [3, 1, 2, 5, 4, 8, 15, 16] },
];

const CATEGORIES = {
  mech:   { label: "Mechanical failure / DNS", on: true },
  hit:    { label: "Taken out or damaged by another driver", on: true },
  team:   { label: "Strategy / pit-wall / car-legality blunder", on: true },
  sc:     { label: "Safety car / VSC timing", on: true },
  track:  { label: "Debris / track surface / animals", on: true },
  injury: { label: "Injury (missed races)", on: true },
  grid:   { label: "Reliability grid penalties (speculative)", on: false },
};

// anchor = the ACTUAL finishing position the driver would have taken; he is inserted
// directly ahead of whoever actually finished there. order breaks ties when two drivers share an anchor.
const INCIDENTS = [
  // ---------------- Norris
  { d: "NOR", r: "NED", s: "R", anchor: 2, cat: "mech", conf: "high",
    title: "Oil leak while 2nd", note: "Running a close 2nd behind Piastri with eight laps left when a minor part failed, the oil leak tripped the engine shutdown and he parked at Turn 9. McLaren took the blame. Restored to 2nd." },
  { d: "NOR", r: "LVG", s: "R", anchor: 2, order: 1, cat: "team", conf: "high",
    title: "Disqualified from 2nd for plank wear", note: "Crossed the line 2nd, then both McLarens were disqualified for excessive skid-block wear: a set-up call by the team. Restored to 2nd." },
  { d: "NOR", r: "QAT", s: "R", anchor: 1, order: 2, cat: "team", conf: "low",
    title: "McLaren didn't pit under the lap-7 safety car", note: "Every other car pitted under the early safety car; McLaren kept both cars out and Zak Brown called it a huge mistake. Norris said it cost him 2nd, though running 3rd he risked being stacked behind Piastri either way. Restored to 2nd, behind Piastri." },
  { d: "NOR", r: "USA", s: "S", anchor: 2, cat: "hit", conf: "med",
    title: "Taken out at the sprint start", note: "Collected in the first-corner crash that began when Piastri was squeezed between Hulkenberg and Alonso. Restored to 2nd." },
  // ---------------- Piastri
  { d: "PIA", r: "QAT", s: "R", anchor: 1, order: 1, cat: "team", conf: "high",
    title: "Lost the win to McLaren's safety-car call", note: "Leading from pole when McLaren left him out under the lap-7 safety car while Verstappen and everyone else pitted. Brown: \"we gave his win away\". Restored to 1st." },
  { d: "PIA", r: "LVG", s: "R", anchor: 3, cat: "team", conf: "high",
    title: "Disqualified from 4th for plank wear", note: "Same set-up problem as Norris: 4th on the road, disqualified for excessive plank wear. Restored to 4th (behind Russell)." },
  { d: "PIA", r: "SGP", s: "R", anchor: 3, cat: "hit", conf: "med",
    title: "Pushed wide by Norris on lap 1", note: "Norris made contact while passing on the opening lap; McLaren judged Norris at fault but didn't swap them. Restored to 3rd." },
  { d: "PIA", r: "HUN", s: "R", anchor: 1, cat: "team", conf: "low",
    title: "Team gave Norris the winning strategy", note: "McLaren switched Norris to the one-stop that won the race and left Piastri on two stops; he finished 0.7s behind. Restored to 1st (low confidence: the call was a team choice, not a failure)." },
  { d: "PIA", r: "ITA", s: "R", anchor: 2, cat: "team", conf: "low",
    title: "Told to hand 2nd back to Norris", note: "A slow Norris pit stop let Piastri through; McLaren ordered him to give the place back. Restored to 2nd." },
  // ---------------- Verstappen
  { d: "VER", r: "MIA", s: "S", anchor: 4, cat: "team", conf: "high",
    title: "Unsafe release penalty in the sprint", note: "Red Bull released him into Antonelli's path in the pit lane; the 10s penalty dropped him from 4th on the road to 17th. Restored to 4th." },
  { d: "VER", r: "AUT", s: "R", anchor: 6, cat: "hit", conf: "med",
    title: "Taken out by Antonelli on lap 1", note: "Antonelli locked up into Turn 3 and hit him; the stewards put Antonelli fully at fault. He'd started 7th and just passed Lawson. Restored to 6th (ahead of Lawson)." },
  { d: "VER", r: "BHR", s: "R", anchor: 5, cat: "team", conf: "low",
    title: "Pit-light failure and a stuck wheel", note: "A wiring fault in Red Bull's pit gantry held him at the first stop and the front-right stuck at the second, dropping him to 20th. Recovered to 6th; said a couple more places were there. Restored to 5th." },
  // ---------------- Russell
  { d: "RUS", r: "GBR", s: "R", anchor: 4, cat: "team", conf: "low",
    title: "Mercedes' slick-tyre gamble after the formation lap", note: "Pitted for slicks at the start just before a long VSC; finished 10th. He said the calls cost a likely 4th, though he also called it a 50/50 he agreed with. Restored to 4th." },
  // ---------------- Leclerc
  { d: "LEC", r: "CHN", s: "R", anchor: 5, order: 1, cat: "team", conf: "high",
    title: "Disqualified from 5th: car underweight", note: "Finished 5th; the car was found underweight after the race. Restored to 5th." },
  { d: "LEC", r: "HUN", s: "R", anchor: 2, cat: "mech", conf: "med",
    title: "Chassis problem from pole", note: "Led from pole, then a chassis problem from lap 40 cost about 2s a lap and he fell to 4th. Ferrari said he had the pace to cover Piastri. Restored to 2nd." },
  { d: "LEC", r: "NED", s: "R", anchor: 4, cat: "hit", conf: "med",
    title: "Spun into the wall by Antonelli", note: "Had passed Russell for 5th; Antonelli's dive at the banked Turn 3 (10s penalty) put him out on lap 53, before Norris's later retirement. Restored to 4th (ahead of Russell)." },
  { d: "LEC", r: "BRA", s: "R", anchor: 4, cat: "hit", conf: "med",
    title: "Hit by Antonelli after Piastri's lunge", note: "Running 3rd at the lap-6 restart when Piastri dived inside Antonelli (10s penalty) and Antonelli was pushed into him, breaking the front-left suspension. Restored to 4th." },
  { d: "LEC", r: "AUS", s: "R", anchor: 6, cat: "team", conf: "low",
    title: "Left out on slicks when the rain returned", note: "Running 5th when it rained again; Ferrari kept both cars out a lap longer than everyone and Vasseur admitted the wrong call. He also spun on the slicks. Restored to 6th." },
  // ---------------- Hamilton
  { d: "HAM", r: "CHN", s: "R", anchor: 5, order: 2, cat: "team", conf: "high",
    title: "Disqualified from 6th: plank wear", note: "Finished 6th, disqualified for excessive skid-block wear. Restored to 6th." },
  { d: "HAM", r: "SGP", s: "R", anchor: 6, cat: "mech", conf: "med",
    title: "Front-left brake failure in the last three laps", note: "Lost 35s in two laps, handed 6th to Leclerc and then took a 5s track-limits penalty while nursing the car home. Restored to 6th." },
  { d: "HAM", r: "AUS", s: "R", anchor: 7, cat: "team", conf: "low",
    title: "Left out on slicks when the rain returned", note: "Running 8th; the same Ferrari call as Leclerc dropped him to 10th. Restored to 7th." },
  { d: "HAM", r: "CAN", s: "R", anchor: 5, cat: "track", conf: "low",
    title: "Hit a groundhog", note: "Struck a groundhog early in the race and ran with floor damage. Restored to 5th (low confidence: the pace cost is hard to measure)." },
  // ---------------- Antonelli
  { d: "ANT", r: "ESP", s: "R", anchor: 7, cat: "mech", conf: "med",
    title: "Power unit failure", note: "On course for 7th when the engine failed. Restored to 7th." },
  { d: "ANT", r: "EMI", s: "R", anchor: 9, cat: "mech", conf: "low",
    title: "Throttle failure at his home race", note: "Lost throttle control on lap 45 while recovering into the points. Restored to 9th." },
  { d: "ANT", r: "GBR", s: "R", anchor: 10, cat: "hit", conf: "low",
    title: "Hit by Hadjar", note: "Taken out by Hadjar's crash in the wet; Mercedes were struggling for pace. Restored to 10th." },
  // ---------------- Albon
  { d: "ALB", r: "CAN", s: "R", anchor: 10, cat: "mech", conf: "low",
    title: "Power unit failure", note: "Retired on lap 11 after a poor start had dropped him just outside the points. Restored to 10th." },
  { d: "ALB", r: "AUT", s: "R", anchor: 10, cat: "mech", conf: "low",
    title: "Car problem, third DNF in a row", note: "Retired on lap 16 while in the fight for points from 12th on the grid; Williams said it looked like the Canada issue. Restored to 10th." },
];

const EXCLUDED = [
  { d: "PIA", r: "AUS", why: "Slid off on the wet grass in the closing laps on slicks: his own error." },
  { d: "PIA", r: "GBR", why: "10s penalty for braking erratically behind the safety car cost him the win. Penalties stay." },
  { d: "PIA", r: "AZE", why: "Jump start and lap-1 crash." },
  { d: "PIA", r: "USA", why: "Sprint: his first-corner crash (The Race rates it his error)." },
  { d: "PIA", r: "BRA", why: "Sprint crash in the wet, and a 10s penalty in the race for the Antonelli/Leclerc collision." },
  { d: "NOR", r: "CAN", why: "Drove into the back of Piastri late in the race." },
  { d: "NOR", r: "SAU", why: "Crashed in qualifying and started 10th." },
  { d: "VER", r: "ESP", why: "Red Bull's late hard-tyre call left him exposed, but the 10s penalty for driving into Russell was his own doing and it's what cost the points." },
  { d: "VER", r: "GBR", why: "Spun at the wet safety-car restart." },
  { d: "VER", r: "SAU", why: "5s penalty for cutting Turn 1 at the start. Penalties stay." },
  { d: "LEC", r: "MIA", why: "Sprint: crashed on the way to the grid in the wet and didn't start." },
  { d: "HAM", r: "BRA", why: "Ran into the back of Colapinto on lap 1 (penalised) and retired with the damage." },
  { d: "HAM", r: "NED", why: "Crashed out on his own in the wet." },
  { d: "ANT", r: "AUT", why: "Took Verstappen out on lap 1." },
  { d: "ANT", r: "NED", why: "Caused the collision with Leclerc and was penalised." },
  { d: "RUS", r: "MON", why: "Drive-through for cutting the chicane." },
  { d: "ALB", r: "LVG", why: "Hit the back of Hamilton (5s penalty) and later retired." },
];
