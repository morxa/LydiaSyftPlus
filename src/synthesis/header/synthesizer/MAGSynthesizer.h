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
        std::size_t n_colors = 0;
        std::string color_formula_agt, color_formula_not_env, color_formula_goal, color_formula_hard;
        double seconds_arena = 0, seconds_env = 0, seconds_agt = 0, seconds_hard = 0, seconds_mag = 0;
    };

    /**
     * \brief Synthesis under the MAG formalization with Emerson-Lei games.
     *
     * All three games are played on one arena, the product of the DFAs of all
     * colours of phi_agt, !phi_env and phi_goal (one shared colour numbering),
     * with the agent as protagonist:
     *  1. !phi_env. V_env is the complement of the agent's winning region.
     *  2. phi_agt. Its winning region is W_agt.
     *  3. phi_agt && (!phi_env || phi_goal), where the states outside V_env end
     *     the game: won if in W_agt, lost otherwise.
     * Games 2 and 3 are skipped if phi_env is inconsistent, game 3 if phi_agt is.
     *
     * An optional hard constraint is conjoined to phi_agt in W_agt and in
     * game 3, but not in the consistency check of phi_agt (an extra game).
     */
    class MAGSynthesizer {
    public:
        MAGSynthesizer(whitemech::lydia::ltlf_plus_ptr agt,
                       whitemech::lydia::ltlf_plus_ptr env,
                       whitemech::lydia::ltlf_plus_ptr goal,
                       InputOutputPartition partition,
                       Player starting_player,
                       whitemech::lydia::ltlf_plus_ptr hard = nullptr);

        MAGResult run() const;

    private:
        whitemech::lydia::ltlf_plus_ptr agt_, env_, goal_, hard_;
        InputOutputPartition partition_;
        Player starting_player_;
    };
}

#endif //LYDIASYFT_MAGSYNTHESIZER_H
