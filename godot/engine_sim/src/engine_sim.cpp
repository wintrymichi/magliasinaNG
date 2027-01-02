// Gives firing-order's engine simulation to Godot. All calls must come from one thread at a time.
#define FIRING_ORDER_NO_APP
#include "firing-order.cpp"

#include <godot_cpp/classes/ref_counted.hpp>
#include <godot_cpp/core/class_db.hpp>
#include <godot_cpp/godot.hpp>

#include <memory>

// Engines of our own beside those of makeEngines(), for the motorbikes.
static std::vector<EngineSpec> ourEngines() {
    std::vector<EngineSpec> list;
    auto add = [&](const std::string &name, const std::string &blurb, const std::function<void(EngineSpec &)> &f) {
        EngineSpec s; s.name = name; s.blurb = blurb; f(s); list.push_back(s);
    };
    // One pulse every other turn: a dry beat low down, which closes to a hard drone at 9000 rpm.
    auto single = [](EngineSpec &s) {
        s.reductionStart = true; s.caseLevel = 0.04; s.starterDecay = 20; s.startOpen = 1;
        s.spragStart = true; s.startLoud = 1.0; s.startHiss = 0.25; s.fadeCrank = true;
        s.cyl = layout({0}, {0}, {0.48});
        s.litres = 0.348; s.boreStroke = 84.5 / 62.0; s.compression = 12.3; s.rodRatio = 1.8;
        s.idle = 1500; s.redline = 9900; s.inertia = 0.017;
        s.breath = 1.25; s.evo = 120; s.evc = 384; s.ivo = 336; s.ivc = 604; s.friction = 1.2; s.burnVar = 0.05; s.topVar = 0.5;
        s.headerDia = 0.038;
        s.exhaust = {{0.52, 0.042, 11000, 0.985}, {0.34, 0.092, 4600, 0.93}, {0.13, 0.040, 9500, 0.97}};
        s.steep = 1.15; s.exNoise = 0.85; s.crackle = 0.22; s.catalyst = 0.3; s.airHz = 9000;
        s.runnerLen = 0.18; s.plenum = 1.3; s.ductLen = 0.30;
        s.inLevel = 0.42; s.mechLevel = 0.17; s.gearWhine = 0.06; s.chatter = 0.01;
        s.mass = 263; s.vmax = 151; s.gears = 6; s.spread = 2.9; s.shiftTime = 0.08;
        s.block = {{1000, 2200, 4200}};
        s.grip = 0.9; s.squeal = 0.7; s.pedalTime = 0.12;
    };
    add("Single 350", "348 cc water-cooled single", single);
    add("Single 125", "125 cc four-stroke single", [&](EngineSpec &s) {
        single(s);
        s.cyl = layout({0}, {0}, {0.42});
        s.litres = 0.125; s.boreStroke = 1.06; s.idle = 1600; s.redline = 11000; s.inertia = 0.0085;
        s.headerDia = 0.026;
        s.exhaust = {{0.50, 0.028, 10000, 0.98}, {0.32, 0.080, 3900, 0.92}, {0.10, 0.026, 8000, 0.96}};
        s.crackle = 0.10; s.runnerLen = 0.14; s.plenum = 0.9; s.inLevel = 0.40; s.mechLevel = 0.20;
        s.block = {{1300, 2700, 4900}};
    });
    auto two = [](EngineSpec &s) {
        for (const EngineSpec &e : makeEngines()) if (e.name == "Two-stroke Dirt Bike") s = e;
    };
    add("Two-stroke 125", "125 cc single with a tuned pipe, 12,000 rpm", [&](EngineSpec &s) {
        two(s);
        s.name = "Two-stroke 125"; s.cyl = layout({0}, {0}, {0.26});
        s.litres = 0.125; s.boreStroke = 1.03; s.idle = 1500; s.redline = 12000; s.inertia = 0.0075; s.burnVar = 0.13;
        s.headerDia = 0.036;
        s.exhaust = {{0.33, 0.046, 12000, 0.99}, {0.16, 0.070, 12000, 0.99}, {0.07, 0.098, 12000, 0.99},
                     {0.035, 0.050, 12000, 0.99}, {0.13, 0.019, 12000, 0.98}, {0.32, 0.034, 1900, 0.90}};
        s.exNoise = 0.9; s.steep = 1.15;
    });
    add("Two-stroke 300", "293 cc single with an expansion chamber", [&](EngineSpec &s) {
        two(s);
        s.name = "Two-stroke 300"; s.cyl = layout({0}, {0}, {0.37});
        s.litres = 0.293; s.boreStroke = 1.0; s.idle = 1500; s.redline = 9300; s.inertia = 0.016;
        s.exhaust[0].len = 0.47; s.exhaust[4].dia = 0.021; s.inLevel = 0.45;
    });
    add("Supersport 600", "599 cc four, 14,500 rpm", [&](EngineSpec &s) {
        for (const EngineSpec &e : makeEngines()) if (e.name == "Superbike Four") s = e;
        s.name = "Supersport 600"; s.cyl = layout(even(4), {0}, {0.300, 0.304, 0.298, 0.306});
        s.litres = 0.599; s.boreStroke = 1.58; s.redline = 15000; s.inertia = 0.016;
        s.headerDia = 0.031;
        s.exhaust = {{0.40, 0.046, 13000, 0.98}, {0.38, 0.100, 9000, 0.955}, {0.10, 0.048, 13000, 0.99}};
        s.runnerLen = 0.13; s.plenum = 1.6;
    });
    return list;
}

class EngineSim : public godot::RefCounted {
    GDCLASS(EngineSim, godot::RefCounted)

    std::unique_ptr<Engine> engine;
    std::unique_ptr<Studio> studio;
    std::vector<float> buffer;

protected:
    static void _bind_methods() {
        using namespace godot;
        ClassDB::bind_method(D_METHOD("setup", "name", "idle", "redline"), &EngineSim::setup);
        ClassDB::bind_method(D_METHOD("start"), &EngineSim::start);
        ClassDB::bind_method(D_METHOD("run"), &EngineSim::run);
        ClassDB::bind_method(D_METHOD("hold", "rpm", "gas", "cut", "glide"), &EngineSim::hold);
        ClassDB::bind_method(D_METHOD("free_idle", "gas"), &EngineSim::free_idle);
        ClassDB::bind_method(D_METHOD("click", "strength"), &EngineSim::click);
        ClassDB::bind_method(D_METHOD("set_place", "place"), &EngineSim::set_place);
        ClassDB::bind_method(D_METHOD("is_starting"), &EngineSim::is_starting);
        ClassDB::bind_method(D_METHOD("get_rpm"), &EngineSim::get_rpm);
        ClassDB::bind_method(D_METHOD("render", "frames"), &EngineSim::render);
    }

public:
    // One of the engines of makeEngines() or ourEngines(), with the idle speed and the limit of the game's car. False: no such engine.
    bool setup(const godot::String &name, double idle, double redline) {
        flushDenormals();
        std::vector<EngineSpec> all = makeEngines();
        for (const EngineSpec &o : ourEngines()) all.push_back(o);
        for (EngineSpec s : all) {
            if (name != godot::String(s.name.c_str())) continue;
            s.idle = idle;
            s.redline = redline;
            engine = std::make_unique<Engine>(s);
            studio = std::make_unique<Studio>();
            return true;
        }
        return false;
    }
    void start() { if (engine) engine->start(); }                    // with the starter motor
    void run() { if (engine) engine->warmStart(); }                  // runs already
    void hold(double rpm, double gas, bool cut, double glide) { if (engine) engine->hold(rpm, gas, cut, true, glide); }
    // Finds its own speed, out of gear: a living idle.
    void free_idle(double gas) { if (engine) { engine->release(); engine->setThrottle(gas); } }
    void click(double strength) { if (engine) engine->click(strength); }
    void set_place(int place) { if (studio) studio->mic = place; }   // 0 outside, 1 engine bay, 2 cabin
    bool is_starting() const { return engine && engine->telemetry().starting; }
    double get_rpm() const { return engine ? engine->telemetry().rpm : 0.0; }

    // Stereo, 48 kHz.
    godot::PackedVector2Array render(int frames) {
        godot::PackedVector2Array out;
        out.resize(frames);
        if (!engine) { out.fill(godot::Vector2()); return out; }
        flushDenormals();
        buffer.resize(2 * frames);
        studio->render(*engine, buffer.data(), frames);
        godot::Vector2 *w = out.ptrw();
        for (int i = 0; i < frames; ++i) w[i] = godot::Vector2(buffer[2 * i], buffer[2 * i + 1]);
        return out;
    }
};

static void init_level(godot::ModuleInitializationLevel level) {
    if (level == godot::MODULE_INITIALIZATION_LEVEL_SCENE) GDREGISTER_CLASS(EngineSim);
}
static void end_level(godot::ModuleInitializationLevel) {}

extern "C" GDExtensionBool GDE_EXPORT engine_sim_init(GDExtensionInterfaceGetProcAddress get, GDExtensionClassLibraryPtr lib, GDExtensionInitialization *init) {
    godot::GDExtensionBinding::InitObject o(get, lib, init);
    o.register_initializer(init_level);
    o.register_terminator(end_level);
    o.set_minimum_library_initialization_level(godot::MODULE_INITIALIZATION_LEVEL_SCENE);
    return o.init();
}
