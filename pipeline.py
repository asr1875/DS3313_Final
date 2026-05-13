import csv
import importlib
import json
import os.path
import sys
from warnings import warn

from src.datasets import download_dataset, TabularDataset
from src.validation import *

with open("config.json", "r") as f:
    config = json.load(f)

assert "dataFileName" in config, 'The name of the data file must be provided by "dataFileName" in config.json.'

raw_data_path = "data/raw/"+config["dataFileName"]
if not os.path.exists(raw_data_path):
    assert "dataURL" in config, '"dataURL" was not provided in config.json, but ' + raw_data_path + " does not exist."
    download_dataset(config["dataURL"], raw_data_path)

if "imports" in config:
    for im in config["imports"]:
        importlib.import_module(im)

with open(raw_data_path) as f:
    if "csvDialect" in config:
        dialect = config["csvDialect"]
    else:
        dialect = "excel"
    reader = csv.reader(f, dialect=dialect)
    if "dataContainsHeaders" in config and not config["dataContainsHeaders"]:
        headers = None
    else:
        headers = next(reader)
    if "columnTypes" in config:
        types = config["columnTypes"]
        if isinstance(types, list):
            for i in range(len(types)):
                types[i] = eval(types[i])
        elif isinstance(types, dict):
            for k in types:
                types[k] = eval(types[k])
    else:
        types = None
    dataset = TabularDataset(list(reader), "logs/"+config["dataFileName"]+".log", headers, types, True)

if "removeColumns" in config:
    dataset.remove_cols(config["removeColumns"])

if "removeColumnsExcept" in config:
    dataset.keep_cols(config["removeColumnsExcept"])

if "removeRows" in config:
    dataset.remove_rows(config["removeRows"])

if "removeRowsExcept" in config:
    dataset.keep_rows(config["removeRowsExcept"])

if "missingValuePlaceholders" in config:
    missings = config["missingValuePlaceholders"]
    if isinstance(missings, dict):
        m = [set() for i in range(len(dataset.headers))]
        for k in missings:
            m[dataset.headers.index(k)] = set(missings[k])
        missings = m
    else:
        if isinstance(missings[0], str):
            missings = set(missings)
        else:
            missings = [set(missing) for missing in missings]
else:
    missings = None
if "interactiveMissingness" in config:
    interactive = config["interactiveMissingness"]
else:
    interactive = None

if "missingReplacement" in config:
    replacement = config["typeReplacement"]
    missing_idxs = dataset.find_missings(missings, interactive)
    replace_vals = []
    for idx in missing_idxs:
        if isinstance(replacement, str):
            replace_vals.append(replacement)
        elif isinstance(replacement, list):
            replace_vals.append(replacement[idx[1]])
        else:
            replace_vals.append(replacement[dataset.col_to_str(idx[1])])
    dataset.replace_idxs(missing_idxs, replace_vals)
elif "missingRemove" in config:
    missing_idxs = dataset.find_missings(missings, interactive)
    mode = config["missingRemove"].lower()
    if mode == "rows":
        dataset.remove_idxs_rows(missing_idxs)
    elif mode == "cols":
        dataset.remove_idxs_cols(missing_idxs)
    elif mode == "error" and len(missing_idxs) > 0:
        print(missing_idxs, "have missing values", file=sys.stderr)
        sys.exit(1)
    elif mode == "print" and len(missing_idxs) > 0:
        print("Indices with missing values:", missing_idxs)

if "typeReplacement" in config:
    replacement = config["typeReplacement"]
    bad_idxs = dataset.find_bad_type_idxs()
    replace_vals = []
    for idx in bad_idxs:
        if isinstance(replacement, str):
            replace_vals.append(replacement)
        elif isinstance(replacement, list):
            replace_vals.append(replacement[idx[1]])
        else:
            replace_vals.append(replacement[dataset.col_to_str(idx[1])])
    dataset.replace_idxs(bad_idxs, replace_vals)
elif "typeRemove" in config:
    bad_idxs = dataset.find_bad_type_idxs()
    mode = config["typeRemove"].lower()
    if mode == "rows":
        dataset.remove_idxs_rows(bad_idxs)
    elif mode == "cols":
        dataset.remove_idxs_cols(bad_idxs)
    elif mode == "error" and len(bad_idxs) > 0:
        print(bad_idxs, "have bad types", file=sys.stderr)
        sys.exit(1)
    elif mode == "print" and len(bad_idxs) > 0:
        print("Indices that cannot be converted to provided type:", bad_idxs)

if "outlierMode" in config:
    if "outlierMagnitude" in config:
        magnitude = config["outlierMagnitude"]
    else:
        magnitude = 3
    if "outlierColumns" in config:
        columns = config["outlierColumns"]
        if isinstance(columns, str):
            columns = [columns]
        outlier_idxs = dataset.find_outliers(columns, config["outlierMode"], magnitude)
        if "outlierReplacement" in config:
            replacement = config["typeReplacement"]
            replace_vals = []
            for idx in outlier_idxs:
                if isinstance(replacement, str):
                    replace_vals.append(replacement)
                elif isinstance(replacement, list):
                    replace_vals.append(replacement[idx[1]])
                else:
                    replace_vals.append(replacement[dataset.col_to_str(idx[1])])
            dataset.replace_idxs(outlier_idxs, replace_vals)
        elif "outlierRemove":
            mode = config["typeRemove"].lower()
            if mode == "rows":
                dataset.remove_idxs_rows(outlier_idxs)
            elif mode == "cols":
                dataset.remove_idxs_cols(outlier_idxs)
            elif mode == "error" and len(outlier_idxs) > 0:
                print(outlier_idxs, "have bad types", file=sys.stderr)
                sys.exit(1)
            elif mode == "print" and len(outlier_idxs) > 0:
                print("Indices that cannot be converted to provided type:", outlier_idxs)

def parse_json_val_rule(rule: dict[str, Any]) -> ValidationRule:
    if "args" in rule:
        args = rule["args"]
    else:
        args = None
    match rule["type"]:
        case "TrueRule": return TrueRule()
        case "FalseRule": return FalseRule()
        case "BooleanFunctionRule": return BooleanFunctionRule(eval(args[0]), *args[1:])
        case "AndRule": return AndRule(*(parse_json_val_rule(r) for r in args))
        case "OrRule": return OrRule(*(parse_json_val_rule(r) for r in args))
        case "NotRule": return NotRule(parse_json_val_rule(args[0]))
        case "ImpliesRule": return ImpliesRule(*(parse_json_val_rule(r) for r in args))
        case "EquivalenceRule": return EquivalenceRule(*(parse_json_val_rule(r) for r in args))
        case "ExistsRule": return ExistsRule(*args[:-1], parse_json_val_rule(args[-1]))
        case "AllRule": return AllRule(*args[:-1], parse_json_val_rule(args[-1]))
        case "ExistsUnique": return ExistsUniqueRule(*args[:-1], parse_json_val_rule(args[-1]))
        case "RenameRule": return RenameRule(*args[:-1], parse_json_val_rule(args[-1]))
        case "CallRule": return CallRule(parse_json_val_rule(args[0]), args[1:])
        case _: raise ValueError("Unable to parse rule: " + str(rule))

if "validationRules" in config:
    for idx, rule in enumerate(config["validationRules"]):
        vars = {"S": dataset}
        if "vars" in rule:
            for s, v in rule["vars"].items():
                vars[s] = eval(v)
        val_rule = parse_json_val_rule(rule["rule"])
        if not val_rule(vars):
            print("Dataset failed validation rule " + str(idx))
            if "exitOnFailedValidation" in config and config["exitOnFailedValidation"]:
                sys.exit(1)

if "addColumns" in config:
    to_add = config["addColumns"]
    if "addColumnsTypes" in config:
        types = config["addColumnsTypes"]
        types = [eval(t) for t in types]
    else:
        types = None
    if "addColumnsInitialValues" in config:
        ivs = config["addColumnsInitialValues"]
    else:
        ivs = None
    dataset.add_cols(to_add, types, ivs)

if "transformations" in config:
    for transform in config["transformations"]:
        func = eval(transform["func"])
        if "rows" in transform:
            rows = transform["rows"]
        else:
            rows = None
        if "columns" in transform:
            cols = transform["columns"]
        else:
            cols = None
        if "cells" in transform:
            idxs = transform["cells"]
            idxs = [(idx[0], dataset.col_to_int(idx[1])) for idx in idxs]
        else:
            idxs = None
        match transform["type"].lower():
            case "cell": dataset.apply_cell_transform(func, rows, cols, idxs)
            case "row": dataset.apply_row_transform(func, rows)
            case "column": dataset.apply_column_transform(func, cols)
            case "dataset": dataset.apply_dataset_transform(func)
            case _: warn("Unknown transform type " + transform["type"]); continue

if "keepColumns" in config:
    dataset.keep_cols(config["keepColumns"])

if "keepRows" in config:
    dataset.keep_rows(config["keepRows"])

curated_data_path = "data/curated/"+config["dataFileName"]
with open(curated_data_path, "w") as f:
    writer = csv.writer(f)
    if dataset.headers is not None:
        writer.writerow(dataset.headers)
    writer.writerows(dataset.data)
del dataset