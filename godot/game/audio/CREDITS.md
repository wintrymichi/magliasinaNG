# Sounds: where they come from

## The engines

Simulated live by [firing-order](https://github.com/Meenic/firing-order), unchanged, in `godot/engine_sim`. Its licence:

    MIT License

    Copyright (c) 2026 Meenic

    Permission is hereby granted, free of charge, to any person obtaining a copy
    of this software and associated documentation files (the "Software"), to deal
    in the Software without restriction, including without limitation the rights
    to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
    copies of the Software, and to permit persons to whom the Software is
    furnished to do so, subject to the following conditions:

    The above copyright notice and this permission notice shall be included in all
    copies or substantial portions of the Software.

    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
    FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
    AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
    OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
    SOFTWARE.

The library that joins it to Godot is linked with [godot-cpp](https://github.com/godotengine/godot-cpp), MIT License:


    Copyright (c) 2017-present Godot Engine contributors.

    Permission is hereby granted, free of charge, to any person obtaining a copy
    of this software and associated documentation files (the "Software"), to deal
    in the Software without restriction, including without limitation the rights
    to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
    copies of the Software, and to permit persons to whom the Software is
    furnished to do so, subject to the following conditions:

    The above copyright notice and this permission notice shall be included in all
    copies or substantial portions of the Software.

    THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
    IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
    FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
    AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
    LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
    OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
    SOFTWARE.

## The fighter

`jet/jet_whine.ogg`, `jet_roar.ogg` and `jet_burner.ogg` are cut by `make_sounds.py --only jet` out of two recordings of a Saab J 35 Draken by
**Work With Sounds / Torsten Nilsson**, licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (also for commercial use; the author must be named). Changed: shortened,
evened out, laid over each other, made deeper.

- [WWS SaabJ35DDrakenstartengineandtaxiing](https://commons.wikimedia.org/wiki/File:WWS_SaabJ35DDrakenstartengineandtaxiing.ogg)
- [WWS SaabJ35DDraken8211passingtwotimes](https://commons.wikimedia.org/wiki/File:WWS_SaabJ35DDraken8211passingtwotimes.ogg)

`jet_blast.ogg`: [explosion-2-s1808](https://bigsoundbank.com/explosion-2-s1808.html) and
[explosion-far-away-s1023](https://bigsoundbank.com/explosion-far-away-s1023.html), Joseph Sardin, BigSoundBank.com.

`jet_gun.ogg`, its cannon: the first burst of an F-35A's GAU-22/A, U.S. Air Force video by Jon Zanone,
[F-35A first GAU-22-A use](https://commons.wikimedia.org/wiki/File:F-35A_first_GAU-22-A_use.webm), public domain (a work of the U.S. government; no endorsement is meant),
and over it, as `jet_gun_end.ogg`, [shot-of-winchester-magnum-xtr-s0397](https://bigsoundbank.com/shot-of-winchester-magnum-xtr-s0397.html), Joseph Sardin, BigSoundBank.com.

`blast_round_0` to `2` and `blast_car_0` and `1`, rounds and cars that go up: [explosion-1-s1807](https://bigsoundbank.com/explosion-1-s1807.html),
[explosion-2-s1808](https://bigsoundbank.com/explosion-2-s1808.html), [explosion-far-away-2-s1806](https://bigsoundbank.com/explosion-far-away-2-s1806.html) and
[explosion-far-away-s1023](https://bigsoundbank.com/explosion-far-away-s1023.html), Joseph Sardin, BigSoundBank.com.

## Crashes and what breaks

`blows/` is cut and laid together by `make_blows.py` out of 94 recordings. Address and
checksum of each: `source/sources_blows.json`. Nothing in them is synthesised.

**These files are not in git** (`.gitignore`): the Sonniss licence lets them go out inside the finished game only, and this repository can be read by all.
`tools/put_blows.sh <tar>` lays them in `blows/` before a build. Without them the older hits of `car/` are heard and breaking is silent.

**USC sound effect libraries** (Gold, Red and Sunset Editorial), University of Southern California, restored by Craig Smith, on
archive.org, [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/):

- G26-24-Tree Crashes ([GOLD_TAPE_26_Crashes](https://archive.org/details/GOLD_TAPE_26_Crashes))
- G26-25-Christmas Tree Crash ([GOLD_TAPE_26_Crashes](https://archive.org/details/GOLD_TAPE_26_Crashes))
- GLASBrk_Small & medium glass breaking; many takes_CS_USC ([SSE_Library_GLASS](https://archive.org/details/SSE_Library_GLASS))
- METLCrsh_Car crash; no engine noise; could be any_CS_USC ([SSE_Library_METAL](https://archive.org/details/SSE_Library_METAL))
- METLCrsh_Car crash; no engine sound until end_CS_USC ([SSE_Library_METAL](https://archive.org/details/SSE_Library_METAL))
- METLCrsh_Car crash; no motor sound; metallic_CS_USC ([SSE_Library_METAL](https://archive.org/details/SSE_Library_METAL))
- METLCrsh_Large hard metal crash; optical_CS_USC ([SSE_Library_METAL](https://archive.org/details/SSE_Library_METAL))
- METLCrsh_Small metal and glass objects fall onto hard_CS_USC ([SSE_Library_METAL](https://archive.org/details/SSE_Library_METAL))
- METLCrsh_Two cars crash foley; good metallic bump_CS_USC ([SSE_Library_METAL](https://archive.org/details/SSE_Library_METAL))
- METLImpt_Car Crashes; four versions_CS_USC ([SSE_Library_METAL](https://archive.org/details/SSE_Library_METAL))
- METLImpt_Car crash sweetener; sideswiping fender_CS_USC ([SSE_Library_METAL](https://archive.org/details/SSE_Library_METAL))
- METLImpt_Man falling on car hood; foley_CS_USC ([SSE_Library_METAL](https://archive.org/details/SSE_Library_METAL))
- METLImpt_Metal foley for car crash; much crunching_CS_USC ([SSE_Library_METAL](https://archive.org/details/SSE_Library_METAL))
- METLImpt_Metal objects hitting and fall_CS_USC ([SSE_Library_METAL](https://archive.org/details/SSE_Library_METAL))

**Sonniss GDC Game Audio Bundles** 2015 to 2023, royalty free: personal and commercial projects, games named, no attribution asked for. The
recordings may not be sold or passed on as a sound library, only as part of a work, so the cut files must not be offered by themselves:

- 3maze, *FINAL IMPACT* (2019): metal_hit_004
- Airborne Sound, *Elements Glass* (2019): Glass,Crush,Debris,Compress,Constant,Heavy,Violent,Uneasy,Neumann; Glass,Plate Glass,Thick,Break,Topple,Schoeps
- Airborne Sound, *Elements Metal* (2019): Metal,Crash,Concrete,Sheet Metal,20 Gauge,Slow,Complex; Metal,Rebar,Drop,Concrete,Low Height,3,Medium Distant
- Alexander Kopeikin, *Black Metal* (2017): steel frame dragged long 03
- Alexander Kopeikin, *Rocks* (2016): rock impact medium 26; rock tumble down debris long 06
- BlueZone, *Heavy Metal Impact Sound Effects* (2019): Bluezone_BC0251_heavy_metal_impact_factory_door_vibrating_02_03; Bluezone_BC0251_heavy_metal_impact_large_tank_01_03; Bluezone_BC0251_heavy_metal_impact_steel_barrel_01
- BlueZone, *Wood Sound Effects* (2019): Bluezone_BC0254_wood_crushing_branches_001_001; Bluezone_BC0254_wood_falling_log_002_006
- Bluezone, *Tank - Explosion Sound Effects* (2020): Bluezone_BC0271_debris_falling_rock_dust_002
- Bluezone Corporation, *Metal Debris* (2018): Bluezone_BC0236_metal_debris_055; Bluezone_BC0236_metal_debris_097
- Bluezone Corporation, *Metal Sound Effects* (2018): Bluezone_BC0231_metal_grinding_013
- BluezoneCorp, *Broken Glass* (2021-2023): Bluezone_BC0274_glass_impact_break_002; Bluezone_BC0274_glass_impact_break_falling_debris_004; Bluezone_BC0274_glass_impact_break_small_014
- BluezoneCorp, *Building Collapse* (2021-2023): Bluezone_BC0275_building_collapse_debris_falling_rock_008; Bluezone_BC0275_building_collapse_debris_falling_rock_rubble_008; Bluezone_BC0275_building_collapse_debris_falling_rock_rubble_glass_010; Bluezone_BC0275_building_collapse_debris_impact_glass_short_009
- BluezoneCorp, *Demolisher - Robot* (2021-2023): Bluezone_BC0290_demolisher_metal_impact_002
- Chris Skyes, *Shards Broken Glass* (2017): Glass,Shards,Smash,Medium Impact,Lots of Large Shards; Window,Small,Break,Medium Impact,Large Amount of Clinking Pieces; Window,Small,Crack,Medium Impact,Bright
- Coll Anderson, *AMBISONICS A - Metal Sound Design Elements* (2020): AMBISONIC_A SD INT Metal Iron Steel Drop Concrete 23 C
- Coll Anderson, *Car Destruction* (2015): EFX EXT Metal Impact Drop 01 A
- Double Trouble Audio, *Junk and Debris* (2017): Pile of Scrap Metal - Metal Scrap Pile, Rustle, Drop, Long Tail 03
- Double Trouble Audio, *Tools and Wood* (2017): Small Wood Pile, Smash
- Double Trouble Audio, *Wood Impacts and Debris* (2017): Impacts Hard - Short Wobbly Tail 01
- Eneas Mentzel, *Debris & Rubble* (2021-2023): DESTRCrsh_Smashing a ceramics tile on concrete  exterior_Eneas Mentzel_Debris & Rubble_04; DESTRCrsh_rummaging through compact wood dry branches_Eneas Mentzel_Debris & Rubble_14; DESTRCrsh_scrap wood falling  interior perspective_Eneas Mentzel_Debris & Rubble_05
- Gamemaster Audio, *Bullet Impact Sounds* (2017): bullet_impact_concrete_brick_01
- InspectorJ, *Wooden Fence Destruction* (2019): Destruction_Wooden_2; WoodenFence_Thud_Multi_1
- Justsoundeffects, *Stones and Debris* (2021-2023): CERMBrk_Ceramic Roof Tile Cracking_JSE_SD; DESTRClpse_Massive Wall Collapsing_JSE_SD
- Matt Script, *Destroyed Piano* (2019): Piano_Destroyed_demolished_broken_Wurlitzer_Upright_hammers_debris_impact_crash_smash_sledge_hammer_03
- Matt Script, *You Me & Debris* (2019): Brick_bricks_shuffle_impact_several_many_moving_laying_cement_hit_fall_10; impact_wood_debris_fall_hit_02; wood_breaking_cracking_snapping_breaking_peeling_bones_break_snap_crack_13
- Mattia Cellotto, *Rocks Momentum* (2016): Collapsed Stone House - Rock Single Large Impacts - 1 Meter. Rock,Large,Impact,Single,Land,Various_04; Eradicated Tree - Stones Large Impacts Debris - 1 Meter. Debris,Stones,Soil,Impact,Rock,Impact,Fall,Various_04; Woodshed - Rock and Wood Large Impacts - 1 Meter. Rock,Wood,Large,Impact,Roll,Various_02
- Mechanical Wave, *Rock Brick and Dirt* (2015): Hit Rock Debris_RBD 02; Scree Rock_RBD 06
- Mechanical Wave, *Rock,Brick and Dirt - Part 02* (2017): Hit Rock into Gravel_RBDII 06
- PMSFX, *Rocky Impacts* (2020): PM_RI_Designed_19 Rocks Impact Hit Big LFE Heavy Designed; PM_RI_Designed_7 Rocks Impact Hit Big LFE Heavy Designed; PM_RI_Source_53 Rocks Impact Hit Single Stone; PM_RI_Source_92 Rocks Impact Hit Single Stone
- PMSFX, *Shattering Bricks* (2020): PM_SB_DESIGNED_IMPACT_116 Impact brick rock dirt gravel designed multi LFE; PM_SB_DESIGNED_IMPACT_48 Impact brick rock dirt gravel designed multi LFE; PM_SB_SOURCE_16 Impact brick rock dirt gravel single hit; PM_SB_SOURCE_61 Impact brick rock dirt gravel single hit
- Pole Position, *Car Debris, Impacts & Crashes* (2017): mercedes_benz_dropped_1m_on_concrete_ls-5_2; peugeot_106_dropped_10m_on_metal_plates_zaxcom_191_1_S; peugeot_106_dropped_5m_on_metal_plates_zaxcom_holophone_1
- Pole Position, *Car Destruction* (2020): Car_Destruction_Chassis_Impact_t36_Ext_Drop_on_Ground_Metal_Crash_Bounce_Various_MKH8060; Car_Destruction_Designed_t44_Impacts_Interor
- Pole Position, *The Junkyard Metal Library* (2020): Metal_Spin_Hub_Cap_Rattle_Many_MKH8060
- Pole Position Production, *The Stone & Sand Library* (2021-2023): Crushed Rock - DROP - Thick - Mono; Roof Tile - DROP - Several - Mono - 100k
- RDGSFX008, *The Metal Shelf* (2015): Metal Shelf Hit 02
- SmartSoundFX, *Impacts, Hits & Whooshes* (2020): IMPACT METAL Short Slam_03
- Sound Spark LLC – Metal Hits, Scrapes and Squeaks, *Sound Spark LLC – Metal Hits, Scrapes and Squeaks* (2019): Metal_Sheets_Sledgehammer_Hit_02
- SoundBits, *Just Impacts - Extension II* (2017): Metal_Hit_Crash_199; Metal_Jolt_Rattle_Scrape_52
- Soundopolis, *Glass Smash Full* (2015): Glass_Break_BeerBottle_702T_Fienup_002; Glass_Break_ChampagneBottle_D50_Fienup_003; Glass_Break_Pane_702T_Fienup_005
- Soundopolis, *Heavy Metal!* (2017): Metal Bang_Collins Axe + Chains_MK4_Fienup_002; Metal Scrape_Medium_Harsh_NT4_Fienup_002
- Sounds Great, *Metal Elements* (2020): metal_clutter_10; pipe_drop_2
- Tatak Audio, *Rocks and Debris* (2020): Tatak_ROCKS_Falling Heavy Dusty Debris

## The tank

`tank/*.ogg` are cut by `make_sounds.py --only tank` out of recordings by Joseph Sardin, BigSoundBank.com (CC0, free for commercial use), all in the draft releases
`godot-recordings` and `godot-recordings-jet`. The gun: shot-of-winchester-magnum-xtr-s0397, rifle-shot-1-s2853, explosion-1-s1807, explosion-2-s1808,
explosion-far-away-s1023, explosion-far-away-2-s1806. The next shell: metal-box-lid-s0053, metal-filing-cabinet-s0773. The tracks and the turret's motor:
falling-sheet-steel-bar-1-s1771, falling-sheet-steel-bar-2-s1772, metal-box-lid-s0053, metal-trash-can-s1266, trash-can-rolling-on-a-road-1-s1287. The squeal: grinding-metal-gate-s0683.

## The exhaust's pops

`car/pop_*.ogg` and `bang_*.ogg` are cut by `make_sounds.py --only exhaust` out of "Volkswagen Golf Mk7 with Armytrix exhaust - engine and exhaust
sound (YouTube bmz77UUEUqc)" by **ARMYTRIX OFFICIAL SECOND CHANNEL** (YouTube), licence [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) (also for
commercial use; the author must be named), from [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Volkswagen_Golf_Mk7_with_Armytrix_exhaust_-_engine_and_exhaust_sound_(YouTube_bmz77UUEUqc).opus).
Changed: single pops cut out; the bangs also made deeper and laid over [explosion-1-s1807](https://bigsoundbank.com/explosion-1-s1807.html), Joseph Sardin, BigSoundBank.com.

## Everything else

Cut by `make_sounds.py` out of recordings by Joseph Sardin, BigSoundBank.com, free also for commercial use; naming
him is not asked for but welcome.

- [ax-on-log-s0705](https://bigsoundbank.com/ax-on-log-s0705.html)
- [ax-on-wood-s0536](https://bigsoundbank.com/ax-on-wood-s0536.html)
- [bell-1-o-clock-s3446](https://bigsoundbank.com/bell-1-o-clock-s3446.html)
- [big-rain-on-car-roof-s1294](https://bigsoundbank.com/big-rain-on-car-roof-s1294.html)
- [bike-on-gravel-mtb-1-s1284](https://bigsoundbank.com/bike-on-gravel-mtb-1-s1284.html)
- [bike-on-gravel-mtb-2-s1285](https://bigsoundbank.com/bike-on-gravel-mtb-2-s1285.html)
- [body-fall-1-s2452](https://bigsoundbank.com/body-fall-1-s2452.html)
- [body-fall-2-s2453](https://bigsoundbank.com/body-fall-2-s2453.html)
- [body-fall-3-s2454](https://bigsoundbank.com/body-fall-3-s2454.html)
- [broken-glass-s0771](https://bigsoundbank.com/broken-glass-s0771.html)
- [broken-twigs-1-s1299](https://bigsoundbank.com/broken-twigs-1-s1299.html)
- [car-door-1-s0971](https://bigsoundbank.com/car-door-1-s0971.html)
- [car-door-2-s1276](https://bigsoundbank.com/car-door-2-s1276.html)
- [car-door-4-s1526](https://bigsoundbank.com/car-door-4-s1526.html)
- [car-door-s0655](https://bigsoundbank.com/car-door-s0655.html)
- [car-interior-80km-h-s0505](https://bigsoundbank.com/car-interior-80km-h-s0505.html)
- [car-on-a-road-s1286](https://bigsoundbank.com/car-on-a-road-s1286.html)
- [carrion-crow-1-s3461](https://bigsoundbank.com/carrion-crow-1-s3461.html)
- [carrion-crow-3-s3463](https://bigsoundbank.com/carrion-crow-3-s3463.html)
- [common-blackbird-12-s3485](https://bigsoundbank.com/common-blackbird-12-s3485.html)
- [common-blackbird-2-s3475](https://bigsoundbank.com/common-blackbird-2-s3475.html)
- [common-blackbird-20-s3493](https://bigsoundbank.com/common-blackbird-20-s3493.html)
- [common-blackbird-5-s3478](https://bigsoundbank.com/common-blackbird-5-s3478.html)
- [computer-mouse-s0029](https://bigsoundbank.com/computer-mouse-s0029.html)
- [defrost-6-s2224](https://bigsoundbank.com/defrost-6-s2224.html)
- [eurasian-blackcap-1-s3466](https://bigsoundbank.com/eurasian-blackcap-1-s3466.html)
- [eurasian-blackcap-4-s3469](https://bigsoundbank.com/eurasian-blackcap-4-s3469.html)
- [fall-of-stone-s1022](https://bigsoundbank.com/fall-of-stone-s1022.html)
- [falling-sheet-steel-bar-1-s1771](https://bigsoundbank.com/falling-sheet-steel-bar-1-s1771.html)
- [falling-sheet-steel-bar-2-s1772](https://bigsoundbank.com/falling-sheet-steel-bar-2-s1772.html)
- [falling-sheet-steel-bar-4-s1774](https://bigsoundbank.com/falling-sheet-steel-bar-4-s1774.html)
- [field-cricket-s1020](https://bigsoundbank.com/field-cricket-s1020.html)
- [flock-sheep-and-cows-s3220](https://bigsoundbank.com/flock-sheep-and-cows-s3220.html)
- [forest-3-s2715](https://bigsoundbank.com/forest-3-s2715.html)
- [forest-wind-in-the-trees-s0904](https://bigsoundbank.com/forest-wind-in-the-trees-s0904.html)
- [glass-burst-s0148](https://bigsoundbank.com/glass-burst-s0148.html)
- [hammer-fall-on-concrete-s1108](https://bigsoundbank.com/hammer-fall-on-concrete-s1108.html)
- [handbrake-activated-1-s3100](https://bigsoundbank.com/handbrake-activated-1-s3100.html)
- [jumping-on-grass-1-s1839](https://bigsoundbank.com/jumping-on-grass-1-s1839.html)
- [metal-filing-cabinet-s0773](https://bigsoundbank.com/metal-filing-cabinet-s0773.html)
- [metal-trash-can-s1266](https://bigsoundbank.com/metal-trash-can-s1266.html)
- [mountain-stream-4-s3217](https://bigsoundbank.com/mountain-stream-4-s3217.html)
- [parisian-ring-road-tunnel-s1078](https://bigsoundbank.com/parisian-ring-road-tunnel-s1078.html)
- [plastic-bottle-crushed-1-s0775](https://bigsoundbank.com/plastic-bottle-crushed-1-s0775.html)
- [plastic-suitcase-s0801](https://bigsoundbank.com/plastic-suitcase-s0801.html)
- [plastic-tube-s0628](https://bigsoundbank.com/plastic-tube-s0628.html)
- [rain-on-puddle-s1290](https://bigsoundbank.com/rain-on-puddle-s1290.html)
- [recent-car-horn-1-s0257](https://bigsoundbank.com/recent-car-horn-1-s0257.html)
- [robin-1-s1667](https://bigsoundbank.com/robin-1-s1667.html)
- [robin-3-s1669](https://bigsoundbank.com/robin-3-s1669.html)
- [screeching-tires-1-s2368](https://bigsoundbank.com/screeching-tires-1-s2368.html)
- [screeching-tires-2-s2369](https://bigsoundbank.com/screeching-tires-2-s2369.html)
- [screeching-tires-3-s2370](https://bigsoundbank.com/screeching-tires-3-s2370.html)
- [screeching-tires-4-s2371](https://bigsoundbank.com/screeching-tires-4-s2371.html)
- [small-waves-rocks-and-beach-s1445](https://bigsoundbank.com/small-waves-rocks-and-beach-s1445.html)
- [steps-on-the-twigs-s1301](https://bigsoundbank.com/steps-on-the-twigs-s1301.html)
- [strong-wind-1-s0146](https://bigsoundbank.com/strong-wind-1-s0146.html)
- [strong-wind-2-s0152](https://bigsoundbank.com/strong-wind-2-s0152.html)
- [summer-rain-on-terrace-s1019](https://bigsoundbank.com/summer-rain-on-terrace-s1019.html)
- [switch-5-s0321](https://bigsoundbank.com/switch-5-s0321.html)
- [tawny-owl-1-s1763](https://bigsoundbank.com/tawny-owl-1-s1763.html)
- [tawny-owl-3-s3459](https://bigsoundbank.com/tawny-owl-3-s3459.html)
- [thunder-10-s3183](https://bigsoundbank.com/thunder-10-s3183.html)
- [thunder-11-s3184](https://bigsoundbank.com/thunder-11-s3184.html)
- [thunder-3-s3114](https://bigsoundbank.com/thunder-3-s3114.html)
- [thunder-4-s3115](https://bigsoundbank.com/thunder-4-s3115.html)
- [thunder-5-s3116](https://bigsoundbank.com/thunder-5-s3116.html)
- [thunder-6-s3179](https://bigsoundbank.com/thunder-6-s3179.html)
- [thunder-9-s3182](https://bigsoundbank.com/thunder-9-s3182.html)
- [thunder-s2718](https://bigsoundbank.com/thunder-s2718.html)
- [trash-can-rolling-on-a-road-1-s1287](https://bigsoundbank.com/trash-can-rolling-on-a-road-1-s1287.html)
- [truck-passage-on-a-wet-floor-s0574](https://bigsoundbank.com/truck-passage-on-a-wet-floor-s0574.html)
- [village-city-center-1-s1346](https://bigsoundbank.com/village-city-center-1-s1346.html)
- [windshield-wipers-slow-2-s3111](https://bigsoundbank.com/windshield-wipers-slow-2-s3111.html)
- [windshield-wipers-slow-s1509](https://bigsoundbank.com/windshield-wipers-slow-s1509.html)

## The radio

Songs in `radio/music/`, made equally loud by `radio/make_music.py`; the old records also cleaned of clicks and hiss. All may be used commercially; those
under CC BY must be named, which this page does (the credits page of the game shows it). Old records are free by age: published before 1927, composer dead for more than 70 years or unknown.

- "Porta Romana bella", Canto popolare milanese. Composer: Anonymous, Milanese popular song. Licence: Public domain, https://commons.wikimedia.org/wiki/Template:PD-user. Source: https://commons.wikimedia.org/wiki/File:Anonimo_-_Porta_Romana_bella.ogg
- "La bella Gigogin", Canto popolare lombardo. Composer: Paolo Giorza (1832-1914), on Lombard folk tunes. Licence: Public domain, https://commons.wikimedia.org/wiki/Template:PD-user. Source: https://commons.wikimedia.org/wiki/File:Paolo_Giorza_-_La_bella_Gigogin.ogg
- "Bushwick Tarantella", Kevin MacLeod. Composer: Kevin MacLeod (living). Licence: Creative Commons Attribution 4.0 (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/. Source: https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1300002
- "Meanwhile in Bavaria", Kevin MacLeod. Composer: Kevin MacLeod (living). Licence: Creative Commons Attribution 4.0 (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/. Source: https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1500057
- "Four Beers' Polka", Kevin MacLeod. Composer: Kevin MacLeod (living). Licence: Creative Commons Attribution 4.0 (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/. Source: https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1100225
- "No Spam Polka", Kevin MacLeod. Composer: Kevin MacLeod (living). Licence: Creative Commons Attribution 4.0 (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/. Source: https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1100132
- "Duet Musette", Kevin MacLeod. Composer: Kevin MacLeod (living). Licence: Creative Commons Attribution 4.0 (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/. Source: https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1100250
- "Cattails", Kevin MacLeod. Composer: Kevin MacLeod (living). Licence: Creative Commons Attribution 4.0 (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/. Source: https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1100743
- "Like a Feather", noaccordion. Composer: noaccordion (not stated separately). Licence: Creative Commons Attribution 3.0 (CC BY 3.0), https://creativecommons.org/licenses/by/3.0/. Source: https://archive.org/details/jamendo-142457
- "Barbarie musette", Pascal Regnaudin. Composer: Pascal Regnaudin (not stated separately). Licence: Creative Commons Attribution 3.0 (CC BY 3.0), https://creativecommons.org/licenses/by/3.0/. Source: https://archive.org/details/jamendo-343210
- "Alpine Fairytale", DeNagua. Composer: DeNagua (not stated separately). Licence: Creative Commons Attribution 3.0 (CC BY 3.0), https://creativecommons.org/licenses/by/3.0/. Source: https://archive.org/details/jamendo-246815
- "St Louis Waltz", Lucas Gonze. Composer: Traditional, US Civil War era (Bruce & Emmett guide, 1862). Licence: CC0 1.0, http://creativecommons.org/publicdomain/zero/1.0/. Source: https://archive.org/details/StLouisWaltz
- "Pietro's Return", Pietro Deiro, 1913. Composer: Pietro Deiro (1888-1954). Licence: Public domain, https://creativecommons.org/publicdomain/mark/1.0/. Source: https://archive.org/details/loc-jukebox-133967-pietro-s-return
- "Ciribiribin", Guido Deiro, 1911. Composer: Alberto Pestalozza (1851-1934). Licence: Public domain, https://creativecommons.org/publicdomain/mark/1.0/. Source: https://archive.org/details/78_ciribiribin-waltz_guido-deiro_gbia0477319b
- "Tesoro mio", Guido Deiro, 1911. Composer: Ernesto Becucci (1845-1905). Licence: Public domain, https://creativecommons.org/publicdomain/mark/1.0/. Source: https://archive.org/details/loc-jukebox-748143-my-treasure-tesoro-mio-tesoro-mio-vals
- "I bersaglieri", Guido Deiro, 1911. Composer: Richard Eilenberg (1848-1925 or 1927). Licence: Public domain, https://creativecommons.org/publicdomain/mark/1.0/. Source: https://archive.org/details/loc-jukebox-748216-sharpshooters-march-i-bersaglieri-polka-marcia-sch-tzenmarsc
- "Verona Waltz", Pietro Deiro, 1914. Composer: Pietro Deiro (1888-1954). Licence: Public domain, https://creativecommons.org/publicdomain/mark/1.0/. Source: https://archive.org/details/loc-jukebox-11801-verona-waltz
- "Valse Caprice n. 1", Pietro Frosini, 1920. Composer: Pietro Frosini (1885-1951). Licence: Public domain, https://creativecommons.org/publicdomain/mark/1.0/. Source: https://archive.org/details/edison-50872_01_7398
- "Il carnevale di Venezia", Pietro Frosini, 1922. Composer: Traditional Italian tune; variations presumably by Frosini (1885-1951). Licence: Public domain, https://creativecommons.org/publicdomain/mark/1.0/. Source: https://archive.org/details/78_carnival-of-venice-variations_frosini_gbia0083226a
- "Estudiantina", Quartetto Alessios-De Filippis, 1915. Composer: Carlo Graziani-Walter (1851-1927). Licence: Public domain, https://creativecommons.org/publicdomain/mark/1.0/. Source: https://archive.org/details/edison-51447_01_4324
- "Luegit vo Bärg und Tal", Fritz Zimmermann, 1918. Composer: Ferdinand Fürchtegott Huber (1791-1863). Licence: Public domain, https://creativecommons.org/publicdomain/mark/1.0/. Source: https://archive.org/details/78_luegit-vo-berg-und-tal-evening-prayer_fritz-zimmerman-f-huber_gbia0527169b
- "Vo Luzern gäge Wäggis zue", Jakob Jost, 1917. Composer: Traditional Swiss folk song (usually credited to Johann Lüthi, 19th century). Licence: Public domain, https://creativecommons.org/publicdomain/mark/1.0/. Source: https://archive.org/details/loc-jukebox-186165-von-luzern-nach-waggis
- "Valzer in la bemolle (Brahms)", Mark Bodino. Composer: Johannes Brahms (1833-1897). Licence: Creative Commons Attribution 3.0 (CC BY 3.0), https://creativecommons.org/licenses/by/3.0/. Source: https://archive.org/details/jamendo-170782

Left out of the 27 recordings found (2027-01-02), because something about them was not certain: De Gemsjäger (author of the words unknown), L'uva fogarina (whose arrangement is not
stated), Tarantella di S. Michele (composer not named), Cicerenella (licence of the guitar sounds not stated). All 27 with their files: branch `claude/radio-candidates-s6vea7`.

The voices of the radio and of the people on the street (`voices/`, 466 lines) were generated with ElevenLabs (model eleven_v4) on the owner's paid plan (Creator, January 2027),
which allows commercial use. Texts: our own. Voices: from the ElevenLabs library or designed for the character from a description (`godot/voices/cast.json`); none copies a real person.
The files are not in the public git; `tools/put_voices.sh <tar>` lays them in `voices/` before a build. Without them the lines are subtitles.
