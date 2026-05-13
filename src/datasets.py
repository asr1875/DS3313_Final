from collections.abc import Iterator, Iterable
from shutil import copyfileobj
from typing import Any, Callable, Optional, Literal
from urllib.request import urlopen
from warnings import warn

def download_dataset(url: str, dest_path: str):
    resp = urlopen(url)
    with open(dest_path, "wb") as f:
        copyfileobj(resp, f)

def is_type(s: str, t: Callable[[str], Any]) -> bool:
    try:
        t(s)
        return True
    except:
        return False

class TabularDataset:
    """
    Class for tabular data.
    """
    def __init__(self, data: list[list[str]], log_file_path: str, headers: Optional[list[str]] = None,
            types: Optional[list[Callable[[str], Any]]|dict[str,Callable[[str], Any]]] = None, is_raw: bool = False) -> None:
        n_col = len(data[0])
        for row in data:
            if len(row) != n_col:
                raise ValueError
        if headers is not None and len(headers) != n_col:
            raise ValueError
        if types is not None and ((len(types) != n_col and not isinstance(types, dict)) or len(types) > n_col):
            raise ValueError
        if headers is None and isinstance(types, dict):
            raise ValueError

        self.data = data
        if is_raw:
            self.log = open(log_file_path, "w")
        else:
            self.log = open(log_file_path, "a")
        self.headers = headers
        self.types = types
    
    def __del__(self) -> None:
        self.log.close()
    
    def __getitem__(self, subscript: tuple[int, int] | int) -> str:
        if isinstance(subscript, int):
            return self.data[subscript]
        else:
            return self.data[subscript[0]][subscript[1]]
    
    def __setitem__(self, key: tuple[int, int], value: str) -> None:
        self.data[key[0]][key[1]] = value

    def col_to_str(self, col: int|str) -> str:
        if isinstance(col, int):
            return self.headers[col]
        else:
            return col
    
    def col_to_int(self, col: int|str) -> int:
        if isinstance(col, int):
            return col
        else:
            return self.headers.index(col)

    def get_column_type(self, col: int|str) -> Callable[[str], Any]:
        if self.types is None:
            return str
        elif isinstance(self.types, dict):
            col = self.col_to_str(col)
            if col not in self.types:
                return str
        else:
            col = self.col_to_int(col)
        return self.types[col]

    def get_column_in_type(self, col: int|str) -> list:
        return [self.get_column_type(col)(cell) for cell in self.col(self.col_to_int(col))]
    
    def get_row_in_type(self, row: int) -> list:
        return [self.get_column_type(j)(cell) for j, cell in enumerate(self.data[row])]
    
    def get_data_in_type(self) -> list[list]:
        types = [self.get_column_type(j) for j in range(len(self.data[0]))]
        return [[types[j](cell) for j, cell in enumerate(row)] for row in self.data]

    def rows(self) -> Iterator[list[str]]:
        for row in self.data:
            yield row
    
    def cols(self) -> Iterator[list[str]]:
        for col in range(self.data[0]):
            yield [row[col] for row in self.data]
    
    def cells(self) -> Iterator[str]:
        for row in self.data:
            for cell in row:
                yield cell
    
    def row(self, row: int) -> Iterator[str]:
        for cell in self.data[row]:
            yield cell
    
    def col(self, col: int|str) -> Iterator[str]:
        col = self.col_to_int(col)
        for row in self.data:
            yield row[col]
    
    def indices(self) -> Iterator[tuple[int, int]]:
        for i in range(len(self.data)):
            for j in range(len(self.data[i])):
                yield i, j
    
    def row_indices(self, row: int) -> Iterator[tuple[int, int]]:
        for j in range(len(self.data[row])):
            yield row, j
    
    def col_indices(self, col: int|str) -> Iterator[tuple[int, int]]:
        col = self.col_to_int(col)
        for i in range(len(self.data)):
            yield i, col

    def find_bad_type_idxs(self) -> bool:
        bad_idxs = []
        if self.types is None:
            warn("find_bad_type_idxs was called on a TabularDataset with no defined types.")
            return bad_idxs
        types = [self.get_column_type(j) for j in range(len(self.data[0]))]
        for i, row in enumerate(self.data):
            for j, cell in enumerate(row):
                if not is_type(cell, types[j]):
                    bad_idxs.append((i, j))
        return bad_idxs

    def find_missings(self, missing_values: Optional[set[str]|list[set[str]]] = None, interactive: Optional[bool] = None) -> list[tuple[int,int]]:
        if missing_values is None:
            missing_values = {"", "NaN", "nan", "NA", "N/A", "n/a", "NULL", "null", "None", "none", ".", "?",
                "unknown", "Unknown", "missing", "Missing", "Not Applicable", "Not applicable", "not applicable"}
            if interactive is None:
                interactive = True
        else:
            if interactive is None:
                interactive = False
        
        missing_idxs = []
        confirmed_missing = [set() for i in range(len(self.data[0]))]
        confirmed_not_missing = [set() for i in range(len(self.data[0]))]
        for idx in self.indices():
            datapoint = self[idx]
            if datapoint in confirmed_not_missing[idx[1]]:
                continue
            elif datapoint in confirmed_missing[idx[1]]:
                missing_idxs.append(idx)
            elif datapoint in (missing_values if isinstance(missing_values, set) else missing_values[idx[1]]):
                if interactive:
                    print('"' + datapoint + '" was found in column ' + (str(idx[1]) if self.headers is None else self.headers[idx[1]]) + " is this a missing value in this column?")
                    while (resp := input("'Y' for yes, 'N' for no, 'A' for yes in all columns, 'X' for no in all columns:").lower()) not in ("y", "n", "a", "x"): pass 
                    if resp == "y":
                        confirmed_missing[idx[1]].add(datapoint)
                    elif resp == "n":
                        confirmed_not_missing[idx[1]].add(datapoint)
                        continue
                    elif resp == "a":
                        for s in confirmed_missing:
                            s.add(datapoint)
                    elif resp == "x":
                        for s in confirmed_not_missing:
                            s.add(datapoint)
                        continue
                missing_idxs.append(idx)
        return missing_idxs
    
    def replace_idxs(self, idxs: Iterable[tuple[int, int]], val: str|Iterable[str]) -> None:
        if isinstance(val, str):
            for idx in idxs:
                self.log.write(f"REPLACE: {idx}; OLD: {self[idx]}; NEW: {val};")
                self[idx] = val
                self.log.write(" SUCCESS;\n")
        else:
            for idx, v in zip(idxs, val, strict=True):
                self.log.write(f"REPLACE: {idx}; OLD: {self[idx]}; NEW: {v};")
                self[idx] = v
                self.log.write(" SUCCESS;\n")
    
    def remove_idxs_rows(self, idxs: Iterable[tuple[int, int]]) -> None:
        self.log.write(f"REMOVE ROWS: {list(idxs)};")
        rows_to_remove = {idx[0] for idx in idxs}
        self.data = [self.data[i] for i in range(len(self.data)) if i not in rows_to_remove]
        self.log.write(" SUCCESS;\n")
    
    def remove_idxs_cols(self, idxs: Iterable[tuple[int, int]]) -> None:
        self.log.write(f"REMOVE COLUMNS: {list(idxs)};")
        cols_to_remove = {idx[1] for idx in idxs}
        col_names_to_remove = {self.col_to_str(col) for col in cols_to_remove}
        self.data = [[row[j] for j in range(len(row)) if j not in cols_to_remove] for row in self.data]
        if self.headers is not None:
            self.headers = [self.headers[j] for j in range(len(self.headers)) if j not in cols_to_remove]
        if self.types is not None:
            if isinstance(self.types, dict):
                for col in col_names_to_remove:
                    if col in self.types:
                        del self.types[col]
            else:
                self.types = [self.types[j] for j in range(len(self.types)) if j not in cols_to_remove]
        self.log.write(" SUCCESS;\n")
    
    def remove_cols(self, cols: Iterable[int|str]) -> None:
        self.remove_idxs_cols([(0, self.col_to_int(j)) for j in cols])
    
    def remove_rows(self, rows: Iterable[int]) -> None:
        self.remove_idxs_rows([(i, 0) for i in rows])

    def keep_cols(self, cols: Iterable[int|str]) -> None:
        cols = {self.col_to_int(col) for col in cols}
        idxs = [(0, col) for col in range(len(self.data[0])) if col not in cols]
        self.remove_idxs_cols(idxs)
    
    def keep_rows(self, rows: Iterable[int]) -> None:
        rows = set(rows)
        self.remove_idxs_rows(((i, 0) for i in range(len(self.data)) if i not in rows))
    
    def add_cols(self, cols: Iterable[str]|int, types: Optional[Iterable[Callable[[str], Any]]] = None, ivs: Optional[list[str]] = None) -> None:
        if not isinstance(cols, int):
            self.log.write(f"ADD COLUMNS: {cols};")
            cols = list(cols)
            n_cols = len(cols)
        else:
            self.log.write(f"ADD COLUMNS: {list(cols)};")
            cols = ["" for j in range(cols)]
            n_cols = cols
        if types is not None:
            types = list(types)
        else:
            types = [str for col in cols]
        if ivs is None:
            ivs = ["" for j in range(n_cols)]
        for i in range(len(self.data)):
            self.data[i] = self.data[i] + ivs
        if self.headers is not None:
            self.headers = self.headers + cols
        if self.types is not None:
            if isinstance(self.types, dict):
                for col, type in zip(cols, types):
                    self.types[col] = type
            else:
                self.types = self.types + types
        self.log.write(" SUCCESS;\n")
    
    def apply_cell_transform[T](self, transform: Callable[[T],T], rows: Optional[Iterable[int]] = None,
            cols: Optional[Iterable[int|str]] = None, idxs: Optional[Iterable[tuple[int, int]]] = None) -> None:
        data = self.get_data_in_type()
        if rows is None and cols is None and idxs is None:
            self.log.write(f"APPLY CELL TRANSFORM: {transform};")
            for i in range(len(data)):
                for j in range(len(data[i])):
                    data[i][j] = str(transform(data[i][j]))
        else:
            rows = set() if rows is None else set(rows)
            cols = set() if cols is None else set((self.col_to_int(col) for col in cols))
            idxs = set() if idxs is None else set(idxs)
            self.log.write(f"APPLY CELL TRANSFORM: {transform} ON " + "" if rows is None else f"ROWS: {list(rows)}"
                + "" if cols is None else f"COLUMNS: {list(cols)}" + + "" if idxs is None else f"CELLS: {list(idxs)}" + ";")
            for i in range(len(data)):
                for j in range(len(data[i])):
                    if i in rows or j in cols or (i, j) in idxs:
                        data[i][j] = str(transform(data[i][j]))
                    else:
                        data[i][j] = self.data[i][j]
        self.data = data
        self.log.write(" SUCCESS;\n")
    
    def apply_row_transform(self, transform: Callable[[list],list], rows: Optional[Iterable[int]] = None) -> None:
        data = self.get_data_in_type()
        self.log.write(f"APPLY ROW TRANSFORM: {transform}")
        if rows is not None:
            rows = set(rows)
            self.log.write(f" ON ROWS: {list(rows)}")
        self.log.write(";")
        for i in range(len(data)):
            if rows is None or i in rows:
                data[i] = transform(data[i])
                data[i] = [str(cell) for cell in data[i]]
            else:
                data[i] = self.data[i]
        self.data = data
        self.log.write(" SUCCESS;\n")
    
    def apply_column_transform[T](self, transform: Callable[[list[T]],list[T]], cols: Optional[Iterable[int|str]] = None) -> None:
        columns = []
        self.log.write(f"APPLY COLUMN TRANSFORM: {transform}")
        if cols is not None:
            cols = {self.col_to_int(col) for col in cols}
            self.log.write(f" ON COLUMNS: {list(cols)}")
        self.log.write(";")
        for j in range(len(self.data[0])):
            if cols is None or j in cols:
                columns.append(transform(self.get_column_in_type(j)))
                columns[-1] = [str(cell) for cell in columns[-1]]
            else:
                columns.append(list(self.col(j)))
        self.data = [[columns[j][i] for j in range(len(columns))] for i in range(len(columns[0]))]
        self.log.write(" SUCCESS;\n")
    
    def apply_dataset_transform[T](self, transform: Callable[[list[list]], list[list]]) -> None:
        self.log.write(f"APPLY DATASET TRANSFORM: {transform};")
        data = transform(self.get_data_in_type())
        self.data = [[str(cell) for cell in row] for row in data]
        self.log.write(" SUCCESS;\n")
    
    def find_outliers(self, cols: Iterable[int|str], method: Literal["IQR", "STDDEV"], magnitude: float = 3) -> list[tuple[int, int]]:
        outlier_idxs = []
        for col in cols:
            column = self.get_column_in_type(col)
            c_idx = self.col_to_int(col)
            if method == "IQR":
                column.sort()
                upper_q = column[len(column)*3//4]
                lower_q = column[len(column)//4]
                iqr = upper_q-lower_q
                for r_idx, datapoint in enumerate(column):
                    if datapoint > upper_q+magnitude*iqr or datapoint < lower_q-magnitude*iqr:
                        outlier_idxs.append((r_idx, c_idx))
            elif method == "STDDEV":
                mean = sum(column)/len(column)
                std_dev = (sum(((cell-mean)**2 for cell in column))/(len(column)+1))**0.5
                for r_idx, datapoint in enumerate(column):
                    if datapoint > mean+magnitude*std_dev or datapoint < mean-magnitude*std_dev:
                        outlier_idxs.append((r_idx, c_idx))
            else:
                raise ValueError
        return outlier_idxs