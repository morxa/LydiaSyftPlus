#include "synthesizer/MAGSynthesizer.h"

#include <chrono>

#include "game/EmersonLei.hpp"
#include "synthesizer/LTLfPlusSynthesizer.h"
#include "lydia/logic/pnf.hpp"

namespace Syft {

    namespace {
        double seconds_since(std::chrono::steady_clock::time_point start) {
            return std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
        }
    }

    MAGSynthesizer::MAGSynthesizer(whitemech::lydia::ltlf_plus_ptr agt,
                                   whitemech::lydia::ltlf_plus_ptr env,
                                   whitemech::lydia::ltlf_plus_ptr goal,
                                   InputOutputPartition partition,
                                   Player starting_player,
                                   whitemech::lydia::ltlf_plus_ptr hard)
        : agt_(std::move(agt)), env_(std::move(env)), goal_(std::move(goal)), hard_(std::move(hard)),
          partition_(std::move(partition)), starting_player_(starting_player) {}

    MAGResult MAGSynthesizer::run() const {
        MAGResult result;
        auto start = std::chrono::steady_clock::now();

        // One PNFVisitor for all three formulas, so that they share one colour
        // numbering. The negation of phi_env is pushed inwards by to_pnf, so its
        // colours are those of !phi_env, not of phi_env.
        auto not_env = env_->ctx().makeLtlfPlusNot(env_);
        whitemech::lydia::PNFVisitor visitor;
        result.color_formula_agt = visitor.apply(*whitemech::lydia::to_pnf(*agt_)).color_formula_;
        result.color_formula_not_env = visitor.apply(*whitemech::lydia::to_pnf(*not_env)).color_formula_;
        auto pnf = visitor.apply(*whitemech::lydia::to_pnf(*goal_));
        result.color_formula_goal = pnf.color_formula_;
        // phi_agt, or phi_agt && hard if there is a hard constraint
        std::string color_formula_agt_hard = result.color_formula_agt;
        if (hard_) {
            pnf = visitor.apply(*whitemech::lydia::to_pnf(*hard_));
            result.color_formula_hard = pnf.color_formula_;
            color_formula_agt_hard = "(" + result.color_formula_agt + " & " + result.color_formula_hard + ")";
        }
        std::string color_formula_mag = "(" + color_formula_agt_hard + " & (" +
            result.color_formula_not_env + " | " + result.color_formula_goal + "))";

        LTLfPlus combined;
        combined.color_formula_ = color_formula_mag;
        combined.formula_to_color_ = pnf.subformula_to_color_;
        combined.formula_to_quantification_ = pnf.subformula_to_quantifier_;
        result.n_colors = combined.formula_to_color_.size();

        LTLfPlusSynthesizer builder(combined, partition_, starting_player_, Player::Agent);
        auto [arena, colors] = builder.build_arena();
        auto mgr = builder.var_mgr()->cudd_mgr();
        result.seconds_arena = seconds_since(start);

        // Game 1: !phi_env. V_env is the complement of the agent's winning region.
        start = std::chrono::steady_clock::now();
        EmersonLei game_env(arena, result.color_formula_not_env, starting_player_, Player::Agent,
                            colors, mgr->bddOne(), mgr->bddZero(), mgr->bddZero(), false);
        ELSynthesisResult res_env = game_env.run_EL();
        result.seconds_env = seconds_since(start);
        result.env_consistent = !res_env.realizability;
        if (!result.env_consistent) return result;
        CUDD::BDD v_env = !res_env.winning_states;

        // Game 2: phi_agt.
        start = std::chrono::steady_clock::now();
        EmersonLei game_agt(arena, result.color_formula_agt, starting_player_, Player::Agent,
                            colors, mgr->bddOne(), mgr->bddZero(), mgr->bddZero(), false);
        ELSynthesisResult res_agt = game_agt.run_EL();
        result.seconds_agt = seconds_since(start);
        result.agt_consistent = res_agt.realizability;
        if (!result.agt_consistent) return result;
        CUDD::BDD w_agt = res_agt.winning_states;

        // With a hard constraint, W_agt is the winning region of phi_agt && hard.
        if (hard_) {
            start = std::chrono::steady_clock::now();
            EmersonLei game_hard(arena, color_formula_agt_hard, starting_player_, Player::Agent,
                                 colors, mgr->bddOne(), mgr->bddZero(), mgr->bddZero(), false);
            w_agt = game_hard.run_EL().winning_states;
            result.seconds_hard = seconds_since(start);
        }

        // Game 3: phi_agt && (!phi_env || phi_goal); leaving V_env ends the game.
        start = std::chrono::steady_clock::now();
        EmersonLei game_mag(arena, color_formula_mag, starting_player_, Player::Agent,
                            colors, mgr->bddOne(), !v_env & w_agt, !v_env & !w_agt, false);
        ELSynthesisResult res_mag = game_mag.run_EL();
        result.seconds_mag = seconds_since(start);
        result.realizability = res_mag.realizability;
        return result;
    }
}
