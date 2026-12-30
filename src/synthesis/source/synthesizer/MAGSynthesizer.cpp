#include "synthesizer/MAGSynthesizer.h"

#include <chrono>
#include <stdexcept>

#include "game/EmersonLei.hpp"
#include "synthesizer/LTLfPlusSynthesizer.h"
#include "lydia/logic/pnf.hpp"

namespace Syft {

    namespace {
        double seconds_since(std::chrono::steady_clock::time_point start) {
            return std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
        }

        /**
         * An Emerson-Lei "game" in which one player chooses both the outputs and
         * the inputs: its winning region is the set of states from which some
         * play satisfies the condition. Also provides the existential
         * reachability and successor computations of the properness test.
         */
        class CooperativeEmersonLei : public EmersonLei {
        public:
            CooperativeEmersonLei(const SymbolicStateDfa &arena, const std::string &color_formula,
                                  const std::vector<CUDD::BDD> &colors, const std::shared_ptr<CUDD::Cudd> &mgr)
                : EmersonLei(arena, color_formula, Player::Agent, Player::Agent, colors,
                             mgr->bddOne(), mgr->bddZero(), mgr->bddZero(), false) {
                quantify_independent_variables_ = std::make_unique<NoQuantification>();
                quantify_non_state_variables_ =
                    std::make_unique<Exists>(var_mgr_->input_cube() * var_mgr_->output_cube());
            }

            /** Whether some play from the initial state reaches a state in target. */
            bool initial_can_reach(const CUDD::BDD &target) const {
                CUDD::BDD reach = target;
                while (true) {
                    CUDD::BDD next = reach | project_into_states(preimage(reach));
                    if (next == reach) break;
                    reach = next;
                }
                return includes_initial_state(reach);
            }

            /** The pairs (state, inputs, outputs) whose successor is in states. */
            CUDD::BDD successor_in(const CUDD::BDD &states) const {
                return states.VectorCompose(transition_vector_);
            }

            bool initial_in(const CUDD::BDD &states) const { return includes_initial_state(states); }
            CUDD::BDD input_cube() const { return var_mgr_->input_cube(); }
            CUDD::BDD output_cube() const { return var_mgr_->output_cube(); }
        };

        /** A(...) or a conjunction of such parts. */
        bool is_syntactic_safety(const whitemech::lydia::LTLfPlusFormula &f) {
            if (dynamic_cast<const whitemech::lydia::LTLfPlusForall *>(&f)) return true;
            if (dynamic_cast<const whitemech::lydia::LTLfPlusTrue *>(&f)) return true;
            if (auto conj = dynamic_cast<const whitemech::lydia::LTLfPlusAnd *>(&f)) {
                for (const auto &arg : conj->get_container())
                    if (!is_syntactic_safety(*arg)) return false;
                return true;
            }
            return false;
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

    MAGResult MAGSynthesizer::run(bool solve_mag, bool check_properness) const {
        if (check_properness && starting_player_ != Player::Agent)
            throw std::runtime_error("The properness test assumes that the agent moves first.");
        MAGResult result;
        auto start = std::chrono::steady_clock::now();

        // One PNFVisitor for all formulas, so that they share one colour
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
        CUDD::BDD v_env = !res_env.winning_states;
        solve_mag = solve_mag && result.env_consistent;
        if (!solve_mag && !check_properness) return result;

        // Game 2: phi_agt.
        start = std::chrono::steady_clock::now();
        EmersonLei game_agt(arena, result.color_formula_agt, starting_player_, Player::Agent,
                            colors, mgr->bddOne(), mgr->bddZero(), mgr->bddZero(), false);
        ELSynthesisResult res_agt = game_agt.run_EL();
        result.seconds_agt = seconds_since(start);
        result.agt_consistent = res_agt.realizability;
        CUDD::BDD w_agt = res_agt.winning_states;
        solve_mag = solve_mag && result.agt_consistent;

        if (check_properness) {
            start = std::chrono::steady_clock::now();
            result.properness_checked = true;
            result.agt_syntactic_safety = is_syntactic_safety(*agt_);

            // Environment side: a reachable state from which phi_env can still be
            // satisfied, but not enforced, is pending.
            CooperativeEmersonLei coop_env(arena, "!(" + result.color_formula_not_env + ")", colors, mgr);
            CUDD::BDD sat_env = coop_env.run_EL().winning_states;
            result.env_satisfiable = coop_env.initial_in(sat_env);
            result.env_proper = result.env_satisfiable &&
                                !coop_env.initial_can_reach(sat_env & !v_env);

            // Agent side, right after the agent's move y: pending if some response
            // leads out of W_agt and some response leads into Sat_agt.
            CooperativeEmersonLei coop_agt(arena, result.color_formula_agt, colors, mgr);
            CUDD::BDD sat_agt = coop_agt.run_EL().winning_states;
            result.agt_satisfiable = coop_agt.initial_in(sat_agt);
            CUDD::BDD some_response_loses = (!coop_agt.successor_in(w_agt)).ExistAbstract(coop_agt.input_cube());
            CUDD::BDD some_response_satisfiable = coop_agt.successor_in(sat_agt).ExistAbstract(coop_agt.input_cube());
            CUDD::BDD pending_agt = (some_response_loses & some_response_satisfiable)
                                        .ExistAbstract(coop_agt.output_cube());
            result.agt_proper = result.agt_satisfiable && !coop_agt.initial_can_reach(pending_agt);
            result.seconds_properness = seconds_since(start);
        }

        if (!solve_mag) return result;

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
        result.mag_solved = true;
        return result;
    }
}
