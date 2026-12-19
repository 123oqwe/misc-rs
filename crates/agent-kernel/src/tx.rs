//! K1 的小工具：decide 一边产生事件（分配 seq、填 at_ms），一边在草稿状态上折叠 evolve。
//! 规则只读这份草稿状态，所以 decide 看到的和重放看到的永远一样。

use crate::evolve::evolve;
use crate::prelude::*;

/// K1：一次 decide 的草稿。收着草稿状态、已产生的事件和要做的事。
pub(crate) struct Tx {
    /// 草稿状态：输入进来时的状态，加上已产生的事件折叠的结果。
    draft: State,
    /// 这次 decide 的时间，填进每条事件的 at_ms。
    now_ms: u64,
    /// 已产生的事件，按顺序，seq 连续。
    events: Vec<Event>,
    /// 要做的事，按顺序。
    effects: Vec<Effect>,
}

impl Tx {
    /// K1：从输入进来时的状态开一份草稿。
    pub(crate) fn new(state: &State, now_ms: u64) -> Tx {
        Tx {
            draft: state.clone(),
            now_ms,
            events: Vec::new(),
            effects: Vec::new(),
        }
    }

    /// K1：结束这次 decide，交出事件和要做的事。
    pub(crate) fn finish(self) -> Step {
        Step::Accepted {
            events: self.events,
            effects: self.effects,
        }
    }
}

impl Tx {
    /// K1：规则读的草稿状态。
    pub(crate) fn state(&self) -> &State {
        &self.draft
    }

    /// K1：产生一条事件：seq = 草稿的 last_seq + 1，at_ms = now_ms，v = LOG_VERSION，再在草稿上折叠 evolve。
    pub(crate) fn emit(&mut self, body: EventBody) {
        let seq = self.draft.last_seq.saturating_add(1);
        let event = Event {
            v: LOG_VERSION,
            seq,
            at_ms: self.now_ms,
            body,
        };
        self.draft = evolve(core::mem::take(&mut self.draft), &event);
        self.events.push(event);
    }

    /// K1：记一件要做的事。
    pub(crate) fn effect(&mut self, effect: Effect) {
        self.effects.push(effect);
    }
}
