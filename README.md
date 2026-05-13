# DS-3313: Data Curation Final Project

## Andrew Roark

# Pipeline

The main curation script can be found in `pipeline.py`. `config.json` provides the configuration settings for the script.
The script performs automated curation to transform raw csv data into a curated product. It records a plaintext log
of the transformations in `logs/{dataFileName}.log`.

## config.json

__Warning__: A malicious `config.json` can execute arbitrary code through several of the options.

Generally, columns can be specified either in terms of index or in terms of the header name.

`config.json` is a json object, where each key is a setting. Only "dataFileName" is always required. The following settings are currently implemented:

1. "dataFileName": A string value that represents the name of the file to save data to.
Raw data is saved in data/raw, in the current working directory, and curated data is saved in data/curated.
2. "dataURL": If the raw data file has not been downloaded, and "dataURL" is provided, download the data from this URL.
3. "dataContainsHeaders": A boolean value representing if the first line of tabular data are column headers.
4. "imports": An array of module names for the script to import, allowing for types other than built-in ones.
5. "csvDialect": The dialect of csv in the input file.
6. "columnTypes": An array or object representing the Python types of the columns. The object connects headers to types.
7. "removeColumns": An array of columns to remove from the dataset before processing.
8. "removeRows": An array of rows to remove from the dataset before processing.
9. "removeColumnsExcept": An array of columns to keep from the dataset before processing.
10. "removeRowsExcept": An array of rows to keep from the dataset before processing.
11. "missingValuePlaceholders": An array of placeholder strings for missing values. A separate array for each column
may also be specified either as an array of arrays, one per column, or as an object with column headers as keys,
and an array of placeholders as values.
12. "interactiveMissingness": A boolean indicating if missing value detection should be done interactively.
13. "missingReplacement": One of a string, array, or object indicating how to replace missing values: a string replaces all missings,
an array is an array of strings, indicating the replacement for each column, and an object indicates the replacement using column headers.
14. "missingRemove": One of "rows", "cols", "error", or "print". "rows" removes any row with a missing value, "cols" removes any column
with a missing value, "error" prints all missing indices and exits if there are any, "print" prints missing indices if there are any.
15. "typeReplacement": Same as "missingReplacement", except for cells with incorrect type.
16. "typeRemove": Same as "missingRemove", except for cells with incorrect type.
17. "outlierMode": One of "IQR" and "STDDEV"; indicates the method of outlier detection, if present.
18. "outlierMagnitude": In IQR mode, the number of IQRs above the third quartile or below the first quartile a datapoint must be to be an outlier.
In STDDEV mode, the number of standard deviations above the mean a datapoint must be to be an outlier.
19. "outlierColumns": An array of column headers or indices indicating the columns to perform outlier checks on.
20. "outlierReplacement": Same as "missingReplacement", except for outlier cells.
21. "outlierRemove": Same as "missingRemove", except for outlier cells.
22. "validationRules": An array of validation rules to test on the data. Each validation rule is an object with key "rule", specifying the rule,
and, optionally, key "vars", which is an object that specifies the variables to pass to the rule with each key being the symbol,
and each value being a Python expression. The symbol "S" is assigned to the dataset object, by default. The value of the "rule" key is an object
with key "type", whose value is the string name of one of the `ValidationRule` subclasses, and another key "args", whose value is an array of
arguments to pass to construct the rule, in the same order as the constructor would take arguments in Python. String arguments are provided
as strings, `ValidationRule` arguments are provided in the same format as this "rule" object, and for `BooleanFunctionRule`, `func` is provided
as a string that is passed to `eval`.
22. "exitOnFailedValidation": A boolean, which if true, causes the script to exit on a failed validation rule.
23. "addColumns": An integer indicating the number of columns to add to the dataset, or an array of column headers to add to the dataset.
24. "addColumnsTypes": An array of the type names of the added columns.
25. "addColumnsInitialValues": An array of the initial string value in each column.
26. "transformations": An array of transformations to apply to the data. Each transformation is an object, where the "func" key represents
the Python function to apply, and the "type" key represents the scope of transformation: "cell" operates on individual cells, "row" operates
on entire rows, "column" operates on entire columns, and "dataset" operates on the entire dataset. If the "cells", "rows", or "columns" keys
are provided (and are compatible with the transformation type), the transformation is limited to those specified units. All three are arrays,
and for "cells" the elements are arrays of length two specifying the row and column.
27. "keepColumns": An array of columns to keep at the end of the script.
28. "keepRows": An array of rows to keep at the end of the script.

# Source Files

The files in the `src` directory can be used to construct new data pipelines. `validation.py` implements validation rules;
new rules can be created by subclassing `ValidationRule`. `datasets.py` implements tabular datasets; non-tabular data would
need a new class. Further work could curate other types of dataset, perhaps implementing a base class within `datasets.py`.
Another avenue of work could be adding statistical analysis, or more advanced curation procedures.