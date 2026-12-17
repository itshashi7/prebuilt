// Everything a presenter might want to change lives here.
// Product names are generic samples until the real catalogue is supplied.

// A personal concept project: the brand and the apartment are fictional.
export const concept = {
  name: "Prebuilt",
  tag: "A concept",
  author: "Hashim Khan N",
  credit: "Concept, 3D and interactive build",
  linkedin: "https://www.linkedin.com/in/hashim-khan-7b07b3223/",   // the link hides itself if this is empty
};

export const finishes = {
  A: { name: "Walnut and brass", short: "Walnut", detail: "Walnut veneer, brushed brass, cream bouclé" },
  B: { name: "White oak and matte black", short: "White oak", detail: "White oak veneer, matte black, light-grey linen" },
};

// Where each 360 view opens (u = 0..1 across the panorama; 0.5 looks north).
export const views = {
  living:    { u: 0.1528, title: "Living",             room: "hall" },                     // over the sofa to the TV wall
  dining:    { u: 0.66, title: "Dining",               room: "hall", arrive: [7.1, 2.6] },   // walk in facing the table
  kitchen:   { u: 0.50, title: "Kitchen",              room: "kitchen" },
  staircase: { u: 0.52, title: "Entrance and stair",   room: "foyer", arrive: [3.1, 9.4] },   // walk in facing the stair
  bedroom:   { u: 0.74, title: "Master bedroom",       room: "bedroom", arrive: [13.0, 3.3] }, // walk in facing the bed
  dressing:  { u: 0.50, title: "Walk-in wardrobe",     room: "dressing", arrive: [9.99, 9.6] }, // down the length of the wardrobe
  bathroom:  { u: 0.27, title: "Master bathroom",      room: "bathroom" },
};

// A product either has one spec, or a different spec per finish (A / B).
export const products = {
  living: [
    { name: "Fluted feature wall, full height", A: "Walnut veneer", B: "White oak veneer" },
    { name: "Floating media console", spec: "Engineered stone, 2.9 m" },
    { name: "Three-seat modular sofa", A: "Cream bouclé", B: "Light-grey linen" },
    { name: "Accent lounge chair", A: "Leather, walnut shell", B: "Black leather, oak frame" },
    { name: "Drum coffee tables, pair", A: "Stone and walnut", B: "Stone and white oak" },
    { name: "Side table and floor lamp", A: "Brushed brass", B: "Matte black" },
    { name: "Herringbone engineered oak floor", spec: "Matt lacquer" },
    { name: "Floating ceiling with LED cove", spec: "3000 K, dimmable, recessed downlights" },
  ],
  dining: [
    { name: "Six-seat dining table", A: "Walnut, 2.2 m", B: "White oak, 2.2 m" },
    { name: "Upholstered dining chairs", A: "Taupe linen, brass legs", B: "Grey linen, black legs" },
    { name: "Linear LED pendant", A: "Brushed brass", B: "Matte black" },
    { name: "Floating sideboard, push-to-open", A: "Walnut veneer", B: "White oak veneer" },
    { name: "Framed art print", A: "Brass frame", B: "Black frame" },
  ],
  kitchen: [
    { name: "Base cabinets, handleless", A: "Greige matt lacquer", B: "Soft-white matt lacquer" },
    { name: "Tall units with integrated fridge, oven and microwave", A: "Walnut veneer", B: "White oak veneer" },
    { name: "Island with fluted front", A: "Walnut, stone top", B: "White oak, stone top" },
    { name: "Engineered stone worktop and backsplash", spec: "20 mm, honed edges" },
    { name: "Undermount sink with pull-out mixer", A: "Steel sink, brushed brass mixer", B: "Steel sink, matte black mixer" },
    { name: "Glass hob and slim chimney", spec: "Four-zone, ducted" },
    { name: "Floating open shelves", A: "Walnut", B: "White oak" },
    { name: "Counter stools and globe pendants", A: "Brass bases", B: "Black bases" },
  ],
  staircase: [
    { name: "Floating cantilever stair", A: "Walnut treads", B: "White oak treads" },
    { name: "Frameless glass balustrade", A: "Brushed brass handrail", B: "Matte black handrail" },
    { name: "Full-height entrance door, 2.4 m", A: "Walnut, brass pull", B: "White oak, black pull" },
    { name: "Ring pendant for double height", A: "Brushed brass", B: "Matte black" },
    { name: "Terrazzo floor", spec: "Large-format, light stone" },
  ],
  bedroom: [
    { name: "Upholstered headboard wall with timber panel", A: "Taupe linen, walnut", B: "Grey linen, white oak" },
    { name: "Platform king bed", A: "Taupe linen base", B: "Grey linen base" },
    { name: "Floating bedside tables", A: "Walnut", B: "White oak" },
    { name: "Floating desk", A: "Walnut", B: "White oak" },
    { name: "Flush doors, 2.4 m, lever handles", A: "Walnut, brass", B: "White oak, black" },
  ],
  dressing: [
    { name: "Open hanging bays with timber fins", A: "Walnut, brushed brass rails", B: "White oak, matte black rails" },
    { name: "Shelving bay and shoe shelves", A: "Walnut", B: "White oak" },
    { name: "Top shelf with LED strip and storage boxes", A: "Greige lacquer boxes", B: "Soft-white lacquer boxes" },
    { name: "Chest of drawers with stone top", A: "Walnut", B: "White oak" },
    { name: "Full-length mirror", A: "Brushed brass frame", B: "Matte black frame" },
    { name: "Recessed downlights", spec: "4000 K neutral white, true to colour" },
  ],
  bathroom: [
    { name: "Floating vanity with stone top", A: "Walnut", B: "White oak" },
    { name: "Countertop basin", spec: "Glazed ceramic" },
    { name: "Wall-mounted basin mixer", A: "Brushed brass", B: "Matte black" },
    { name: "Backlit mirror", spec: "3000 K LED" },
    { name: "Wall-hung WC with concealed cistern", A: "Brass flush plate", B: "Black flush plate" },
    { name: "Rain shower, valve and linear drain", A: "Brushed brass", B: "Matte black" },
    { name: "Walk-in shower screen", spec: "10 mm clear glass" },
    { name: "Large-format wall tiles, full height", spec: "Gloss white, stacked" },
  ],
};
