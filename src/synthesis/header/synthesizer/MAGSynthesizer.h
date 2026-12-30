#ifndef LYDIASYFT_MAGSYNTHESIZER_H
#define LYDIASYFT_MAGSYNTHESIZER_H

#include <string>

#include "Player.h"
#include "game/InputOutputPartition.h"
#include "lydia/logic/ltlfplus/base.hpp"

namespace Syft {

    struct MAGResult {
        /** The environment can enforce phi_env from the initial state. */
        bool env_consistent = false;
        /** The agent can enforce phi_agt from the initial state. */
        bool agt_consistent = false;
        /** Realizability under MAG; meaningful only if both are consistent. */
        bool realizability = false;
        bool mag_solved = false;

        /** Properness test; meaningful only if properness_checked. */
        bool properness_checked = false;
        bool env_satisfiable = false, env_proper = false;
        bool agt_satisfiable = false, agt_proper = false;
        /** phi_agt is a conjunction of A(...) parts (sufficient, not necessary). */
        bool agt_syntactic_safety = false;

        std::size_t n_colors = 0;
        std::string color_formula_agt, color_formula_not_env, color_formula_goal, color_formula_hard;
        double seconds_arena = 0, seconds_env = 0, seconds_agt = 0, seconds_hard = 0, seconds_mag = 0;
        double seconds_properness = 0;
    };

    /**
     * \brief Synthesis under the MAG formalization with Emerson-Lei games, and
     * the properness test for the conditions of Proposition 2.
     *
     * All games are played on one arena, the product of the DFAs of all colours
     * of phi_agt, !phi_env and phi_goal (one shared colour numbering). MAG uses
     * three agent games:
     *  1. !phi_env. V_env is the complement of the agent's winning region.
     *  2. phi_agt. Its winning region is W_agt.
     *  3. phi_agt && (!phi_env || phi_goal), where the states outside V_env end
     *     the game: won if in W_agt, lost otherwise.
     * Game 3 is skipped if phi_env or phi_agt is inconsistent.
     *
     * An optional hard constraint is conjoined to phi_agt in W_agt and in
     * game 3, but not in the consistency check of phi_agt (an extra game).
     *
     * The properness test (agent moves first) adds two cooperative games, which
     * give the states from which phi_env, resp. phi_agt, can still be satisfied
     * (Sat_env, Sat_agt), and checks on the reachable states:
     *  - phi_env is proper iff it is satisfiable and no reachable state is in
     *    Sat_env but not in V_env;
     *  - phi_agt is proper for the agent iff it is satisfiable and from no
     *    reachable state is there a move y after which some response leads out
     *    of W_agt and some response leads into Sat_agt.
     */
    class MAGSynthesizer {
    public:
        MAGSynthesizer(whitemech::lydia::ltlf_plus_ptr agt,
                       whitemech::lydia::ltlf_plus_ptr env,
                       whitemech::lydia::ltlf_plus_ptr goal,
                       InputOutputPartition partition,
                       Player starting_player,
                       whitemech::lydia::ltlf_plus_ptr hard = nullptr);

        MAGResult run(bool solve_mag = true, bool check_properness = false) const;

    private:
        whitemech::lydia::ltlf_plus_ptr agt_, env_, goal_, hard_;
        InputOutputPartition partition_;
        Player starting_player_;
    };
}

#endif //LYDIASYFT_MAGSYNTHESIZER_H
