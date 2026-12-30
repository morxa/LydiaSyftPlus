#include <fstream>
#include <iostream>
#include <memory>
#include <sstream>

#include <CLI/CLI.hpp>
#include <lydia/parser/ltlfplus/driver.hpp>

#include "game/InputOutputPartition.h"
#include "synthesizer/MAGSynthesizer.h"

namespace {
    whitemech::lydia::ltlf_plus_ptr parse_file(const std::string& file,
                                               const std::shared_ptr<whitemech::lydia::AstManager>& context) {
        std::ifstream stream(file);
        std::string formula;
        getline(stream, formula);
        whitemech::lydia::parsers::ltlfplus::LTLfPlusDriver driver(context);
        std::stringstream formula_stream(formula);
        driver.parse(formula_stream);
        return std::static_pointer_cast<const whitemech::lydia::LTLfPlusFormula>(driver.get_result());
    }
}

int main(int argc, char** argv) {
    CLI::App app{"LydiaSyft-MAG: LTLf+ synthesis under the MAG formalization (Emerson-Lei)"};

    std::string env_file, agt_file, goal_file, hard_file, partition_file;
    int starting_player_id = 1;
    bool verbose = false;
    bool properness = false, properness_only = false;
    app.add_option("-e,--env", env_file, "LTLf+ file with the environment assumption")
        ->required()->check(CLI::ExistingFile);
    app.add_option("-a,--agt", agt_file, "LTLf+ file with the agent assumption")
        ->required()->check(CLI::ExistingFile);
    app.add_option("-g,--goal", goal_file, "LTLf+ file with the goal")
        ->required()->check(CLI::ExistingFile);
    app.add_option("--hard", hard_file,
                   "LTLf+ file with a hard constraint, conjoined to phi_agt except in its consistency check")
        ->check(CLI::ExistingFile);
    app.add_option("-p,--partition-file", partition_file, "Path to partition file")
        ->required()->check(CLI::ExistingFile);
    app.add_option("-s,--starting-player", starting_player_id,
                   "Starting player:\nagent=1 (default);\nenvironment=0.");
    app.add_flag("-v,--verbose", verbose, "Print colour formulas and the time of each game");
    app.add_flag("--properness", properness,
                 "Also check whether phi_env and phi_agt meet the conditions of Proposition 2");
    app.add_flag("--properness-only", properness_only, "Only run the properness test, not MAG");
    CLI11_PARSE(app, argc, argv);

    // One context for all formulas, so that equal subformulas get one colour.
    auto context = std::make_shared<whitemech::lydia::AstManager>();
    auto env = parse_file(env_file, context);
    auto agt = parse_file(agt_file, context);
    auto goal = parse_file(goal_file, context);
    whitemech::lydia::ltlf_plus_ptr hard = hard_file.empty() ? nullptr : parse_file(hard_file, context);

    Syft::Player starting_player = starting_player_id ? Syft::Player::Agent : Syft::Player::Environment;
    Syft::InputOutputPartition partition = Syft::InputOutputPartition::read_from_file(partition_file);

    Syft::MAGSynthesizer synthesizer(agt, env, goal, partition, starting_player, hard);
    Syft::MAGResult result = synthesizer.run(!properness_only, properness || properness_only);

    if (verbose) {
        std::cout << "colours: " << result.n_colors << "\n"
                  << "colour formula phi_agt: " << result.color_formula_agt << "\n"
                  << "colour formula !phi_env: " << result.color_formula_not_env << "\n"
                  << "colour formula phi_goal: " << result.color_formula_goal << "\n"
                  << "colour formula hard: " << result.color_formula_hard << "\n"
                  << "time arena: " << result.seconds_arena << " s\n"
                  << "time game !phi_env: " << result.seconds_env << " s\n"
                  << "time game phi_agt: " << result.seconds_agt << " s\n"
                  << "time game phi_agt && hard: " << result.seconds_hard << " s\n"
                  << "time game MAG: " << result.seconds_mag << " s" << std::endl;
    }
    auto yes_no = [](bool b) { return b ? "yes" : "no"; };
    if (result.properness_checked) {
        bool prop2 = result.env_proper && result.agt_proper && result.agt_syntactic_safety;
        std::cout << "phi_env satisfiable: " << yes_no(result.env_satisfiable) << "\n"
                  << "phi_env proper: " << yes_no(result.env_proper) << "\n"
                  << "phi_agt satisfiable: " << yes_no(result.agt_satisfiable) << "\n"
                  << "phi_agt proper for the agent: " << yes_no(result.agt_proper) << "\n"
                  << "phi_agt safety (syntactic): " << yes_no(result.agt_syntactic_safety) << "\n"
                  << "Proposition 2 applies: " << yes_no(prop2) << "\n"
                  << "time properness test: " << result.seconds_arena + result.seconds_env +
                         result.seconds_agt + result.seconds_properness << " s (arena "
                  << result.seconds_arena << " s, games 1 and 2 "
                  << result.seconds_env + result.seconds_agt << " s, cooperative games and checks "
                  << result.seconds_properness << " s)" << std::endl;
        if (properness_only) return 0;
    }
    if (!result.env_consistent) {
        std::cout << "MAG: the environment assumption is INCONSISTENT" << std::endl;
    } else if (!result.agt_consistent) {
        std::cout << "MAG: the agent assumption is INCONSISTENT" << std::endl;
    } else if (result.realizability) {
        std::cout << "MAG synthesis is REALIZABLE" << std::endl;
    } else {
        std::cout << "MAG synthesis is UNREALIZABLE" << std::endl;
    }
    return 0;
}
