// Gives firing-order's engine simulation to Godot. All calls must come from one thread at a time.
#define FIRING_ORDER_NO_APP
#include "firing-order.cpp"

#include <godot_cpp/classes/ref_counted.hpp>
#include <godot_cpp/core/class_db.hpp>
#include <godot_cpp/godot.hpp>

#include <memory>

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
    // One of the engines of makeEngines(), with the idle speed and the limit of the game's car. False: no such engine.
    bool setup(const godot::String &name, double idle, double redline) {
        flushDenormals();
        for (EngineSpec s : makeEngines()) {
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
