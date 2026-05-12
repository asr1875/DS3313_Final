"""
This module implements data validation rules. `ValidationRule` is the base class, and every other method is a subclass of it.
`ValidationRule`s specify the rule to be evaluated when instantiated. `ValidationRule` objects may be called, taking a dictionary
that maps symbols to objects as input, and producing a boolean value as output. Symbols are `str` objects, and the attributes
of a symbol may accessed using `.`, so `sym.attr` would get attribute `attr` from symbol `sym`.

Caution: Classes may return objects of a different type when instantiated.

The following concrete rules are implemented in this module:
1. `TrueRule`: Returns `True` for any data.
2. `FalseRule`: Returns `False` for any data.
3. `BooleanFunctionRule`: Evaluates a boolean function with the specified symbols as arguments.
4. `AndRule`: Returns `True` when all of the specified rules returns `True`.
5. `OrRule`: Returns `True` when any of the specified rules returns `True`.
6. `NotRule`: Returns the logical not of the specified rule.
7. `ImpliesRule`: Returns the result of a chain of logical implications.
8. `EquivalenceRule`: Returns `True` when the specified rules all return the same value.
9. `ExistsRule`: Returns `True` when there is an assignment of the specified symbols that makes the specified rule `True`.
10. `AllRule`: Returns `True` when every possible assignment of the specified symbols makes the specified rule `True`.
11. `ExistsUniqueRule`: `ExistsRule`, but additionally, there may be no other assignment fulfilling the specified rule.
12. `RenameRule`: Renames specified symbols; then, it applies the specified rule.
13. `CallRule`: Calls a symbol and assigns the result to a symbol.
"""
from __future__ import annotations
from collections.abc import Callable
import operator
from typing import Any
import itertools

def _get_sym(sym: str, vars: dict[str, Any]) -> Any:
    """
    Handles attributes of symbols, notated like `sym.attr`.
    """
    var = None
    first = True
    for component in sym.split("."):
        if first:
            var = vars[component]
            first = False
        else:
            var = getattr(var, component)
    return var

def _set_sym(sym: str, val: Any, vars: dict[str, Any]) -> None:
    """
    Unused, modifying objects isn't ideal. Handles attributes of symbols, notated like `sym.attr`.
    """
    split = sym.rsplit(".", 1)
    if len(split) == 1:
        vars[sym] = val
    else:
        item = _get_sym(split[0], vars)
        setattr(item, split[1], val)

class ValidationRule:
    """
    Base class for validation rules. You generally should not instantiate this class, and instead use a subclass.

    When instantiated, `ValidationRule`s specify a rule to test on incoming data, which may be applied by calling the `ValidationRule` object.
    
    By default, `ValidationRule` objects may be combined using `&`, `|`, and `~` to produce the logical and, or, and not, respectively.
    Unfortunately, Python does not permit overriding the `and`, `or`, and `not` operators.
    """
    def __and__(self, other: ValidationRule) -> ValidationRule:
        return AndRule(self, other)
    
    def __or__(self, other: ValidationRule) -> ValidationRule:
        return OrRule(self, other)
    
    def __invert__(self) -> ValidationRule:
        return NotRule(self)
    
    def __call__(self, vars: dict[str, Any] = {}) -> bool:
        raise NotImplementedError(str(type(self)) + " does not implement a validation procedure.")

class TrueRule(ValidationRule):
    """
    A tautology: returns `True` for any data.
    """
    def __call__(self, vars: dict[str, Any] = {}) -> bool:
        return True

class FalseRule(ValidationRule):
    """
    A contradiction: returns `False` for any data.
    """
    def __call__(self, vars: dict[str, Any] = {}) -> bool:
        return False

class BooleanFunctionRule(ValidationRule):
    """
    Evaluates boolean function `func` with `*syms` as the inputs.

    For example, `BooleanFunctionRule(f, 'x', 'y')` will evaluate `f(x,y)` when called.

    This function can be used for testing equality, disequality, or inequality with the respective method in the operator library.
    """
    def __init__(self, func: Callable[..., bool], *syms: str):
        self.func = func
        self.syms = syms
    
    def __call__(self, vars: dict[str, Any] = {}) -> bool:
        return self.func(*(_get_sym(sym, vars) for sym in self.syms))

class AndRule(ValidationRule):
    """
    The logical and of `ValidationRule`s. This class supports any number of `ValidationRule`s.
    It returns `True` if, and only if, every provided `ValidationRule` returns `True`.
    This also implies, in the vacuous case, that if no `ValidationRule` is provided, `True` should always be returned.

    Reductions:
    1. Remove any provided `TrueRule`s.
    2. If any `FalseRule` is provided, reduce to `FalseRule`.
    3. If no rules are specified (other than `TrueRule`s), reduce to `TrueRule`.
    4. If one rule is specified (other than `TrueRule`s), reduce to that rule.
    5. If any `AndRule`s are specified, replace each `AndRule` with its subrules.
    """
    def __new__(cls, *rules: ValidationRule) -> ValidationRule:
        reduced_rules = [rule for rule in rules if not isinstance(rule, TrueRule)]
        if any((isinstance(rule, FalseRule) for rule in reduced_rules)):
            return FalseRule()
        elif len(reduced_rules) == 0:
            return TrueRule()
        elif len(reduced_rules) == 1:
            return reduced_rules[0]
        else:
            return super().__new__(cls, *rules)
        
    def __init__(self, *rules: ValidationRule) -> None:
        rule_list = []
        for rule in rules:
            if isinstance(rule, AndRule):
                for subrule in rule.rules:
                    rule_list.append(subrule)
            elif not isinstance(rule, TrueRule):
                rule_list.append(rule)
        self.rules = tuple(rule_list)
    
    def __call__(self, vars: dict[str, Any] = {}) -> bool:
        return all((rule(vars) for rule in self.rules))

class OrRule(ValidationRule):
    """
    The logical or of `ValidationRule`s. This class supports any number of `ValidationRule`s.
    It returns `True` if, and only if, at least one of the provided `ValidationRule` returns `True`.
    This also implies, in the vacuous case, that if no `ValidationRule` is provided, `False` should always be returned.

    Reductions:
    1. Remove any provided `FalseRule`s.
    2. If any `TrueRule` is provided, reduce to `TrueRule`.
    3. If no rules are specified (other than `FalseRule`s), reduce to `FalseRule`.
    4. If one rule is specified (other than `FalseRule`s), reduce to that rule.
    5. If any `OrRule`s are specified, replace each `OrRule` with its subrules.
    """
    def __new__(cls, *rules: ValidationRule) -> ValidationRule:
        reduced_rules = [rule for rule in rules if not isinstance(rule, FalseRule)]
        if any((isinstance(rule, TrueRule) for rule in reduced_rules)):
            return TrueRule()
        elif len(reduced_rules) == 0:
            return FalseRule()
        elif len(reduced_rules) == 1:
            return reduced_rules[0]
        else:
            return super().__new__(cls, *rules)
    
    def __init__(self, *rules: ValidationRule) -> None:
        rule_list = []
        for rule in rules:
            if isinstance(rule, OrRule):
                for subrule in rule.rules:
                    rule_list.append(subrule)
            elif not isinstance(rule, FalseRule):
                rule_list.append(rule)
        self.rules = tuple(rule_list)
    
    def __call__(self, vars: dict[str, Any] = {}) -> bool:
        return any((rule(vars) for rule in self.rules))

class NotRule(ValidationRule):
    """
    The logical not of a `ValidationRule`.

    Reductions:
    1. If the provided `ValidationRule` is a `NotRule`, reduce to the subrule of the `NotRule`.
    2. If the provided `ValidationRule` is a `TrueRule`, reduce to `FalseRule`.
    3. If the provided `ValidationRule` is a `FalseRule`, reduce to `TrueRule`.
    4. If the provided `ValidationRule` is an `AndRule` or `OrRule`, apply DeMorgan's law.
    """
    def __new__(cls, rule: ValidationRule) -> ValidationRule:
        if isinstance(rule, NotRule):
            return rule.rule
        elif isinstance(rule, TrueRule):
            return FalseRule()
        elif isinstance(rule, FalseRule):
            return TrueRule()
        elif isinstance(rule, AndRule):
            return OrRule(*(NotRule(r) for r in rule.rules))
        elif isinstance(rule, OrRule):
            return AndRule(*(NotRule(r) for r in rule.rules))
        else:
            return super().__new__(cls, rule)

    def __init__(self, rule: ValidationRule) -> None:
        self.rule = rule
    
    def __call__(self, vars: dict[str, Any] = {}) -> bool:
        return not self.rule(vars)

class ImpliesRule(ValidationRule):
    """
    Logical implies of the provided `ValidationRule`s. It defines a chain of implications, so if `A`, `B`, and, `C` are `ValidationRule`s,
    `ImpliesRule(A,B,C)` represents `A=>B=>C`, or equivalently, `A=>B & B=>C`. With two arguments, `ImpliesRule` forms a simple implication.
    With less than two, it reduces to `TrueRule`.

    This class does not instantiate `ImpliesRule` objects.
    """
    def __new__(cls, *args: ValidationRule) -> ValidationRule:
        return AndRule(*(~args[i]|args[i+1] for i in range(len(args)-1)))

class EquivalenceRule(ValidationRule):
    """
    Logical equivalence of the provided `ValidationRule`s. An `EquivalenceRule` returns true if, and only if, all of
    the provided `ValidationRule`s return `True`, or all return `False`.

    This class does not instantiate `EquivalenceRule` objects.
    """
    def __new__(cls, *args: ValidationRule) -> ValidationRule:
        return AndRule(args)|~OrRule(args)

class ExistsRule(ValidationRule):
    """
    An existential quantifier: returns true if, and only if, there is an assignment to the specified symbols
    from the specified sets (represented by symbols) such that the provided `ValidationRule` returns `True`.

    Instantiation: `ExistsRule(symbol, setSymbol, symbol, setSymbol, ..., rule)` (Must have an odd number of arguments)
    
    Arguments provided to `ExistsRule` are interpreted in pairs, up to, but excluding, the last argument.
    Within each pair, the first argument, `symbol` represents the symbol to be assigned, and the second argument,
    `setSymbol`, represents the symbol of the set containing the values that can be assigned to the first symbol.
    `symbol` should not be an object attribute. (`setSymbol` may be one, though)
    
    The last argument, `rule` is the `ValidationRule` against which all possible assignments should be checked.

    When calling an `ExistsRule`, all of the `setSymbol`s should be assigned to objects with an `__iter__` method.
    Warning: if one of the specified `symbol`s is defined when calling an `ExistsRule`, it will be overwritten
    when evaluating the `rule`, which can produce unexpected behavior.

    Reductions:
    1. If no `symbol`, `setSymbol` pairs are specified, reduce to `rule`.
    2. If `rule` is a `TrueRule` or `FalseRule`, reduce to `rule`.
    """
    def __new__(cls, *args: str|ValidationRule) -> ValidationRule:
        if len(args) % 2 == 0:
            raise ValueError("ExistsRule must be constructed with an odd number of arguments; see docstring for details.")
        if len(args) == 1 or isinstance(args[-1], (TrueRule, FalseRule)):
            return args[-1]
        else:
            return super().__new__(cls, *args)

    def __init__(self, *args: str|ValidationRule):
        if len(args) % 2 == 0:
            raise ValueError("ExistsRule must be constructed with an odd number of arguments; see docstring for details.")
        self.rule = args[-1]
        vars = [args[i] for i in range(0, len(args)-1, 2)]
        sets = [args[i] for i in range(1, len(args)-1, 2)]
        if isinstance(self.rule, ExistsRule):
            vars += list(self.rule.vars)
            sets += list(self.rule.sets)
            self.rule = self.rule.rule
        self.vars = tuple(vars)
        self.sets = tuple(sets)

        if len(vars) != len(set(vars)):
            raise ValueError("ExistsRule may only have one definition per symbol.")
        
    def __call__(self, vars: dict[str, Any] = {}) -> bool:
        vars_copy = vars.copy()
        for assignment in itertools.product(*(_get_sym(s, vars) for s in self.sets)):
            for i in range(len(self.vars)):
                vars_copy[self.vars[i]] = assignment[i]
            if self.rule(vars_copy):
                return True
        return False

class AllRule(ValidationRule):
    """
    A universal quantifier: returns `True` if, and only if, the provided `ValidationRule` returns `True` for every
    possible assignment of the symbols. See `ExistsRule` for instantiation and calling semantics.

    This class does not instantiate `AllRule` objects, and instead, it simply returns `~ExistsRule(...,~rule)`.
    """
    def __new__(cls, *args: str|ValidationRule) -> ValidationRule:
        if len(args) % 2 == 0:
            raise ValueError("AllRule must be constructed with an odd number of arguments; see docstring for details.")
        return ~ExistsRule(*args[:-1], ~args[-1])

class ExistsUniqueRule(ValidationRule):
    """
    This method returns `True` if, and only if, there is exactly one assignment of the symbols that makes the provided
    `ValidationRule` return `True`. See `ExistsRule` for instantiation and calling semantics.

    Like `AllRule`, this class does not instantiate `ExistsUniqueRule` objects, it is instead expressed in terms of other `ValidationRule`s.
    """
    def __new__(cls, *args: str|ValidationRule) -> ValidationRule:
        if len(args) % 2 == 0:
            raise ValueError("ExistsUniqueRule must be constructed with an odd number of arguments; see docstring for details.")
        dummies = (args[i] if i % 2 == 1 else "_ExistsUniqueRuleDummy_"+args[i] for i in range(len(args)-1))
        renames = (dummies[i] if i % 2 == 0 else args[i-1] for i in range(len(args)-1))

        eq_rule = AndRule((BooleanFunctionRule(operator.eq, renames[i], renames[i+1]) for i in range(0,len(renames),2)))

        # Short-circuiting in AndRule and ExistsRule makes this sufficiently efficient
        return ExistsRule(*args[:-1], args[-1] & ~ExistsRule(*dummies, RenameRule(*renames, args[-1]) & ~eq_rule))

class RenameRule(ValidationRule):
    """
    `RenameRule` calls a provided `ValidationRule` after renaming symbols. Symbols that map to an already existing symbol overwrite
    the existing symbol, unless that symbol also maps somewhere else. Symbols may not map to an object attribute. When an object
    attribute maps to a symbol, the original attribute remains untouched. (whereas regular symbols have the originals removed in the mapping)

    The initialization syntax is similar to `ExistsRule`: Arguments are parsed in pairs, where the first symbol is mapped to the second.
    The last argument is the `ValidationRule` to apply. This means that an odd number of arguments must be supplied. Symbols may only map
    to a single symbol, and multiple symbols may not map to the same symbol. Symbols may swap places, so `a` may map to `b` when `b`
    maps to `a`.

    Reductions:
    1. If the provided rule is a `RenameRule`, combine into a single `RenameRule`.
    2. If a `RenameRule` does not rename any variables, reduce to the provided `ValidationRule`.
    3. If the provided rule is a `TrueRule` or `FalseRule`, reduce to the provided rule.
    """
    def __new__(cls, *args: str|ValidationRule) -> ValidationRule:
        if len(args) % 2 == 0:
            raise ValueError("RenameRule requires an odd number of args.")
        elif len(args) == 1 or isinstance(args[-1], (TrueRule, FalseRule)):
            return args[-1]
        
        s_map = {args[i]: args[i+1] for i in range(0, len(args)-1, 2) if args[i] != args[i+1]}
        rule = args[-1]
        if isinstance(rule, RenameRule):
            c_map = {}
            r_map = rule.mapping
            mapped_v = set()
            for k, v in s_map.items():
                if v in r_map:
                    if k != r_map[v]:
                        c_map[k] = r_map[v]
                    mapped_v.add(v)
                else:
                    c_map[k] = v
            for k, v in r_map.items():
                if k not in mapped_v and k not in c_map:
                    c_map[k] = v
            s_map = c_map
            rule = rule.rule
        
        if len(s_map) == 0:
            return args[-1]
        else:
            obj = super().__new__(cls, *args)
            obj.mapping = s_map
            obj.rule = rule
            return obj
    
    def __call__(self, vars: dict[str, Any]) -> bool:
        m_vars = {}
        for k, v in self.mapping.items():
            try:
                m_vars[v] = _get_sym(k, vars)
            except: pass
        for k, v in vars.items():
            if k not in m_vars and k not in self.mapping:
                m_vars[k] = v
        return self.rule(m_vars)

class CallRule(ValidationRule):
    """
    Applies `rule` after assigning `sym` with `func(*args)`. `sym`, `func`, and each `arg` is a symbol. `sym` may not be an attribute.
    """
    def __init__(self, rule: ValidationRule, sym: str, func: str, *args: str):
        self.rule = rule
        self.sym = sym
        self.func = func
        self.args = args
    
    def __call__(self, vars: dict[str, Any]):
        vc = vars.copy()
        vc[self.sym] = _get_sym(self.func, vars)(*(_get_sym(sym, vars) for sym in self.args))
        return self.rule(vc)