import re, os
from uuid import uuid4

class CompilationError(Exception):
    pass

multipliers = ["[>++++++++++<-]>", "[<++++++++++>-]<"]
expanders = {
    1: {">": ">", "<": "<", "+": "+", "-": "-", "[": "[", "]": "]"},
    2: {
        ">": ">>>>",
        "<": "<<<<",
        "+": ">+<+[>-]>[->>+<]<<",
        "-": ">+<[>-]>[->>-<]<<-",
        "[": ">+<[>-]>[->+>[<-]<[<]>[-<+>]]<-[+<",
        "]": ">+<[>-]>[->+>[<-]<[<]>[-<+>]]<-]<",
    },
    4: {
        ">": ">>>>>",
        "<": "<<<<<",
        "+": "+[<+>>>>>+<<<<-]<[>+<-]+>>>>>[<<<<<->>>>>[-]]<<<<<[->>+[<<+>>>>>+<<<-]<<[>>+<<-]+>>>>>[<<<<<->>>>>[-]]<<<<<[->>>+[<<<+>>>>>+<<-]<<<[>>>+<<<-]+>>>>>[<<<<<->>>>>[-]]<<<<<[->>>>+<<<<]]]>",
        "-": "[<+>>>>>+<<<<-]<[>+<-]+>>>>>[<<<<<->>>>>[-]]<<<<<[->>[<<+>>>>>+<<<-]<<[>>+<<-]+>>>>>[<<<<<->>>>>[-]]<<<<<[->>>[<<<+>>>>>+<<-]<<<[>>>+<<<-]+>>>>>[<<<<<->>>>>[-]]<<<<<[->>>>-<<<<]>>>-<<<]>>-<<]>-",
        "[": "[>>>>+>>>>>+<<<<<<<<<-]>>>>>>>>>[<<<<<<<<<+>>>>>>>>>-]<<<<<[[-]<<<<<+>>>>>]<<<[>>>+>>>>>+<<<<<<<<-]>>>>>>>>[<<<<<<<<+>>>>>>>>-]<<<<<[[-]<<<<<+>>>>>]<<[>>+>>>>>+<<<<<<<-]>>>>>>>[<<<<<<<+>>>>>>>-]<<<<<[[-]<<<<<+>>>>>]<[>+>>>>>+<<<<<<-]>>>>>>[<<<<<<+>>>>>>-]<<<<<[[-]<<<<<+>>>>>]<<<<<[[-]>",
        "]": "[>>>>+>>>>>+<<<<<<<<<-]>>>>>>>>>[<<<<<<<<<+>>>>>>>>>-]<<<<<[[-]<<<<<+>>>>>]<<<[>>>+>>>>>+<<<<<<<<-]>>>>>>>>[<<<<<<<<+>>>>>>>>-]<<<<<[[-]<<<<<+>>>>>]<<[>>+>>>>>+<<<<<<<-]>>>>>>>[<<<<<<<+>>>>>>>-]<<<<<[[-]<<<<<+>>>>>]<[>+>>>>>+<<<<<<-]>>>>>>[<<<<<<+>>>>>>-]<<<<<[[-]<<<<<+>>>>>]<<<<<]>",
    },
}


def _power_series(k, m):
    x = int(k)
    if not k:
        return ""
    if not x and len(k) < 2:
        return ""
    if len(k) < 2:
        return "+" * x
    top, rest = k[0], k[1:]
    return "+" * int(top) + multipliers[m] + _power_series(rest, 1 - m)


def power_series(x):
    if not x:
        return ""
    if len(str(x)) & 1:
        return _power_series(str(x), 0)
    return _power_series(str(x), 0) + "[<+>-]<"


def getstr(x):
    normal, power = "+" * x, power_series(x)
    if len(normal) < len(power):
        return normal
    return power


def is_ident(x):
    return x.isalpha() or x.isdigit() or x == "_"


class ExtendedDict(dict):
    def __init__(self, bff):
        super().__init__()
        self.bff = bff

    def __getitem__(self, item):
        try:
            return super().__getitem__(item)
        except BaseException as e:
            if not item.startswith("__"):
                raise e
            return super().__getitem__(self.bff.decorate_var(item))

    def __contains__(self, item):
        if super().__contains__(item):
            return True
        if not item.startswith("__"):
            return False
        return super().__contains__(self.bff.decorate_var(item))


class BFFuck(object):
    """Main implementation of BFFuck, a compiler making brainfucking easier"""

    def __init__(self, playfield=15, force_trivial_literals=False):
        """
        Init object, playfield is the number of bytes used for temporary memory,
        the smaller the playfield is, the faster the final program is,
        but setting playfield to a number that is too small causes problems,
        especially if you want to use integer output.

        If the force_trivial_literals flag is True, integer literals will always be a bunch of +'s instead of multipliers.
        This makes the code faster and sometimes even shorter.
        """
        self.valdict = ExtendedDict(self)  # Variable address
        self.library_dict = {}  # Library dictionary
        self.uuid_dict = {}  # Library UUID dictionary
        self.current_file_decorator = ""  # Current file decorator
        self.bf = ""  # Brainfuck program
        self.ptr = 0  # Current pointer
        self.mem = playfield  # Leftmost unused memory
        self.stack = []  # Stack for while loop
        self.ifstack = []  # Stack for if statement
        self.ifvarstack = []
        self.whilevarstack = []
        self.haveelse = []
        self.playfield = playfield
        self.force_trivial_literals = force_trivial_literals
        self.struct_table = {}
        pass

    def decorate_var(self, var):
        return "_private_" + self.current_file_decorator + var

    def movptr(self, pos):
        """Creates brainfuck that moves the pointer to a specific position"""
        if pos > self.ptr:
            p = ">" * (pos - self.ptr)
            self.ptr = pos
            return p
        if pos < self.ptr:
            p = "<" * (self.ptr - pos)
            self.ptr = pos
            return p
        return ""

    def get_struct_members(self, struct_name):
        if struct_name not in self.struct_table:
            raise CompilationError(f"Struct '{struct_name}' does not exist")
        result = []
        for i, j in self.struct_table[struct_name]:
            if j:
                for k in self.get_struct_members(j):
                    result.append("." + i + k)
            else:
                result.append("." + i)
        return result

    def program(self, code):
        """Compile one line of strict BFFuck program"""
        code, self.current_file_decorator = self.undecorate(code)
        if "<-" in code:
            v = code.split("<-")
            if len(v) > 2:
                raise CompilationError("BFFuck currently does not support multiple <-'s")
            val, stmt = v[0], v[1]
            if val not in self.valdict or stmt not in self.valdict or val == stmt:
                raise CompilationError(
                    "Move instruction can only move between distinct variables"
                )
            self.bf += (
                self.movptr(self.valdict[val])
                + "[-]"
                + self.movptr(self.valdict[stmt])
                + "["
                + self.movptr(self.valdict[val])
                + "+"
                + self.movptr(self.valdict[stmt])
                + "-]"
            )
        elif "->" in code:
            v = code.split("->")
            if len(v) > 2:
                raise CompilationError("BFFuck currently does not support multiple ->'s")
            val, stmt = v[1], v[0]
            if val not in self.valdict or stmt not in self.valdict or val == stmt:
                raise CompilationError(
                    "Move instruction can only move between distinct variables"
                )
            self.bf += (
                self.movptr(self.valdict[val])
                + "[-]"
                + self.movptr(self.valdict[stmt])
                + "["
                + self.movptr(self.valdict[val])
                + "+"
                + self.movptr(self.valdict[stmt])
                + "-]"
            )
        elif "=" in code:
            v = code.split("=")
            if len(v) > 2:
                raise CompilationError("BFFuck currently does not support multiple ='s")
            val, stmt = v[0], v[1]
            if val.startswith("__"):
                val = self.decorate_var(val)
            if val in self.valdict:
                self.bf += self.movptr(self.valdict[val])
            else:
                self.bf += self.movptr(self.mem)
                self.valdict[val] = self.mem
                self.mem += 2
            if stmt == "inc":
                self.bf += ","
            elif stmt == "in":
                tmppos = self.ptr
                self.bf += self.movptr(0)
                self.bf += "[-]>[-]+[[-]>[-],[+[-----------[>[-]++++++[<------>-]<--<<[->>++++++++++<<]>>[-<<+>>]<+>]]]<]<"  # https://esolangs.org/wiki/Brainfuck_algorithms#Input_a_decimal_number
                self.bf += (
                    self.movptr(tmppos)
                    + "[-]"
                    + self.movptr(0)
                    + "["
                    + self.movptr(tmppos)
                    + "+"
                    + self.movptr(0)
                    + "-]"
                )
            elif stmt.isdigit():
                if not self.force_trivial_literals:
                    self.bf += (
                        "[-]"
                        + self.movptr(0)
                        + getstr(int(stmt))
                        + "["
                        + self.movptr(self.valdict[val])
                        + "+"
                        + self.movptr(0)
                        + "-"
                        + "]"
                    )
                else:
                    self.bf += "[-]" + "+" * int(stmt)
            else:
                if stmt in self.valdict:
                    self.bf += (
                        self.movptr(self.valdict[val])
                        + "[-]"
                        + self.movptr(self.valdict[stmt])
                    )
                    self.bf += (
                        "["
                        + self.movptr(self.valdict[val])
                        + "+"
                        + self.movptr(0)
                        + "+"
                        + self.movptr(self.valdict[stmt])
                        + "-"
                        + "]"
                        + self.movptr(0)
                        + "["
                        + self.movptr(self.valdict[stmt])
                        + "+"
                        + self.movptr(0)
                        + "-"
                        + "]"
                    )
                else:
                    raise CompilationError(f"Variable '{stmt}' not found")
        else:
            if code.startswith("moveto("):
                if not (code.endswith(")")):
                    raise CompilationError("Unmatched bracket")
                else:
                    vn = code[7:-1]
                    if vn not in self.valdict:
                        raise CompilationError(f"Variable '{vn}' not found")
                    else:
                        self.bf += self.movptr(self.valdict[vn])
            elif code.startswith("while("):
                if not (code.endswith(")")):
                    raise CompilationError("Unmatched bracket")
                else:
                    vn = code[6:-1]
                    if not vn.isdigit():
                        if vn not in self.valdict:
                            raise CompilationError(f"Variable '{vn}' not found")
                        else:
                            self.bf += self.movptr(self.valdict[vn])
                            self.bf += "["
                            self.stack.append(self.valdict[vn])
                    else:
                        if int(vn):  # while(1) is equivalent to while(2), while(3), etc
                            self.valdict["0"] = self.mem
                            self.mem += 2
                            self.bf += self.movptr(self.valdict["0"]) + "+["
                            self.stack.append(self.valdict["0"])
                        else:  # Skip program
                            self.temp = self.bf
                            self.stack.append(-1)
            elif code.startswith(
                "if("
            ):  # https://esolangs.org/wiki/Brainfuck_algorithms#if_(x)_{_code_}
                self.haveelse.append(False)
                if not (code.endswith(")")):
                    raise CompilationError("Unmatched bracket")
                else:
                    vn = code[3:-1]
                    x, y, z = self.mem, self.mem + 1, self.mem + 2
                    self.mem += 6
                    if not vn.isdigit():
                        if vn not in self.valdict:
                            raise CompilationError(f"Variable '{vn}' not found")
                        else:
                            self.bf += (
                                self.movptr(x)
                                + "["
                                + "-"
                                + "]"
                                + self.movptr(y)
                                + "["
                                + "-"
                                + "]"
                                + self.movptr(self.valdict[vn])
                                + "["
                                + self.movptr(x)
                                + "+"
                                + self.movptr(y)
                                + "+"
                                + self.movptr(self.valdict[vn])
                                + "-"
                                + "]"
                                + self.movptr(x)
                                + "["
                                + self.movptr(self.valdict[vn])
                                + "+"
                                + self.movptr(x)
                                + "-"
                                + "]+"
                                + self.movptr(y)
                                + "["
                            )
                            self.ifstack.append(self.valdict[vn])
                            self.ifvarstack.append(x)
                    else:
                        self.ifvarstack.append(-1)
                        if int(vn):
                            self.ifstack.append(-1)
                        else:
                            self.temp = self.bf
                            self.ifstack.append(-2)  # Skip program
            elif code == "endif":
                if not self.ifstack:
                    raise CompilationError("End if without if")
                prev = self.ifstack.pop()
                x = self.ifvarstack.pop()
                if prev == -2:
                    self.bf = self.temp + "]"
                elif prev == -1:
                    pass
                else:
                    if not self.haveelse[-1]:
                        self.bf += self.movptr(x + 1) + "[-]]"
                    else:
                        self.bf += self.movptr(x) + "-]"
                    self.haveelse.pop()
            elif code == "endwhile":
                if not self.stack:
                    raise CompilationError("End while without while")
                prev = self.stack.pop()
                if prev == -1:
                    self.bf = self.temp
                else:
                    self.bf += self.movptr(prev)
                    self.bf += "]"
            elif code == "else":
                self.haveelse[-1] = True
                if not self.ifstack:
                    raise CompilationError("Else without if")
                prev = self.ifstack.pop()
                x = self.ifvarstack.pop()
                y = x + 1
                z = prev
                if prev == -2:
                    self.bf = self.temp + "]"
                    self.ifstack.append(-1)
                elif prev == -1:
                    self.temp = self.bf
                    self.ifstack.append(-2)
                else:
                    self.bf += (
                        self.movptr(x)
                        + "-"
                        + self.movptr(y)
                        + "[-]]"
                        + self.movptr(x)
                        + "["
                    )
                    self.ifstack.append(z)
                    self.ifvarstack.append(x)
            elif code.startswith("outc("):
                if not (code.endswith(")")):
                    raise CompilationError("Unmatched bracket")
                else:
                    vn = code[5:-1]
                    if not vn.isdigit():
                        if vn not in self.valdict:
                            raise CompilationError(f"Variable '{vn}' not found")
                        else:
                            self.bf += self.movptr(self.valdict[vn])
                            self.bf += "."
                    else:
                        ivn = int(vn)
                        self.bf += self.movptr(0) + "[-]" + getstr(ivn) + ".[-]"
            elif code.startswith("out("):
                if not (code.endswith(")")):
                    raise CompilationError("Unmatched bracket")
                else:
                    vn = code[4:-1]
                    if not vn.isdigit():
                        if vn not in self.valdict:
                            raise CompilationError(f"Variable '{vn}' not found")
                        else:
                            self.bf += self.movptr(self.valdict[vn])
                            self.bf += (
                                "["
                                + self.movptr(0)
                                + "+"
                                + self.movptr(self.playfield - 1)
                                + "+"
                                + self.movptr(self.valdict[vn])
                                + "-]"
                            )
                            self.bf += (
                                self.movptr(0)
                                + ">[-]>[-]+>[-]+<[>[-<-<<[->+>+<<]>[-<+>]>>]++++++++++>[-]+>[-]>[-]>[-]<<<<<[->-[>+>>]>[[-<+>]+>+>>]<<<<<]>>-[-<<+>>]<[-]++++++++[-<++++++>]>>[-<<+>>]<<]<[.[-]<]<[-]"
                            )  # https://esolangs.org/wiki/Brainfuck_algorithms#Print_value_of_cell_x_as_number_for_ANY_sized_cell_(eg_8bit,_100000bit_etc)
                            self.bf += (
                                self.movptr(self.playfield - 1)
                                + "["
                                + self.movptr(self.valdict[vn])
                                + "+"
                                + self.movptr(self.playfield - 1)
                                + "-"
                                + "]"
                            )
                    else:
                        ivn = int(vn)
                        self.bf += (
                            self.movptr(0)
                            + "[-]"
                            + getstr(ivn)
                            + ">[-]>[-]+>[-]+<[>[-<-<<[->+>+<<]>[-<+>]>>]++++++++++>[-]+>[-]>[-]>[-]<<<<<[->-[>+>>]>[[-<+>]+>+>>]<<<<<]>>-[-<<+>>]<[-]++++++++[-<++++++>]>>[-<<+>>]<<]<[.[-]<]<[-]"
                        )
            elif code.startswith("add("):
                expr = code[4:-1]
                w = expr.split(",")
                if len(w) != 2:
                    raise CompilationError("add() needs 2 arguments")
                else:
                    a, b = w[0], w[1]
                    if a in self.valdict:
                        if b.isdigit():
                            if self.force_trivial_literals:
                                self.bf += self.movptr(self.valdict[a])
                                self.bf += "+" * int(b)
                            else:
                                self.bf += (
                                    self.movptr(0)
                                    + getstr(int(b))
                                    + "["
                                    + self.movptr(self.valdict[a])
                                    + "+"
                                    + self.movptr(0)
                                    + "-"
                                    + "]"
                                )
                        else:
                            if b in self.valdict:
                                self.bf += (
                                    self.movptr(self.playfield - 1)
                                    + "[-]"
                                    + self.movptr(self.valdict[b])
                                    + "["
                                    + self.movptr(self.valdict[a])
                                    + "+"
                                    + self.movptr(self.playfield - 1)
                                    + "+"
                                    + self.movptr(self.valdict[b])
                                    + "-"
                                    + "]"
                                    + self.movptr(self.playfield - 1)
                                    + "["
                                    + self.movptr(self.valdict[b])
                                    + "+"
                                    + self.movptr(self.playfield - 1)
                                    + "-"
                                    + "]"
                                )  # https://esolangs.org/wiki/Brainfuck_algorithms#x%C2%B4_=_x_+_y
                            else:
                                raise CompilationError(f"Variable '{b}' not found")
                    else:
                        raise CompilationError(f"Variable '{a}' not found")
            elif code.startswith("sub("):
                expr = code[4:-1]
                w = expr.split(",")
                if len(w) != 2:
                    raise CompilationError("sub() needs 2 arguments")
                else:
                    a, b = w[0], w[1]
                    if a in self.valdict:
                        if b.isdigit():
                            self.bf += self.movptr(self.valdict[a])
                            self.bf += "-" * int(b)
                        else:
                            if b in self.valdict:
                                self.bf += (
                                    self.movptr(self.playfield - 1)
                                    + "[-]"
                                    + self.movptr(self.valdict[b])
                                    + "["
                                    + self.movptr(self.valdict[a])
                                    + "-"
                                    + self.movptr(self.playfield - 1)
                                    + "+"
                                    + self.movptr(self.valdict[b])
                                    + "-"
                                    + "]"
                                    + self.movptr(self.playfield - 1)
                                    + "["
                                    + self.movptr(self.valdict[b])
                                    + "+"
                                    + self.movptr(self.playfield - 1)
                                    + "-"
                                    + "]"
                                )  # https://esolangs.org/wiki/Brainfuck_algorithms#x%C2%B4_=_x_-_y
                            else:
                                raise CompilationError(f"Variable '{b}' not found")
                    else:
                        raise CompilationError(f"Variable '{a}' not found")
            elif code.startswith("mul("):
                expr = code[4:-1]
                w = expr.split(",")
                if len(w) != 2:
                    raise CompilationError("mul() needs 2 arguments")
                else:
                    a, b = w[0], w[1]
                    tmppos = self.ptr
                    if a in self.valdict:
                        if b.isdigit():
                            self.bf += (
                                self.movptr(self.playfield - 3)
                                + "[-]"
                                + "+" * int(b)
                                + self.movptr(self.playfield - 1)
                                + "["
                                + "-"
                                + "]"
                                + self.movptr(self.playfield - 2)
                                + "["
                                + "-"
                                + "]"
                                + self.movptr(self.valdict[a])
                                + "["
                                + self.movptr(self.playfield - 2)
                                + "+"
                                + self.movptr(self.valdict[a])
                                + "-"
                                + "]"
                                + self.movptr(self.playfield - 2)
                                + "["
                                + self.movptr(self.playfield - 3)
                                + "["
                                + self.movptr(self.valdict[a])
                                + "+"
                                + self.movptr(self.playfield - 1)
                                + "+"
                                + self.movptr(self.playfield - 3)
                                + "-"
                                + "]"
                                + self.movptr(self.playfield - 1)
                                + "["
                                + self.movptr(self.playfield - 3)
                                + "+"
                                + self.movptr(self.playfield - 1)
                                + "-"
                                + "]"
                                + self.movptr(self.playfield - 2)
                                + "-"
                                + "]"
                                + self.movptr(self.playfield - 3)
                                + "[-]"
                            )
                        else:
                            if b in self.valdict:
                                self.bf += (
                                    self.movptr(self.playfield - 1)
                                    + "["
                                    + "-"
                                    + "]"
                                    + self.movptr(self.playfield - 2)
                                    + "["
                                    + "-"
                                    + "]"
                                    + self.movptr(self.valdict[a])
                                    + "["
                                    + self.movptr(self.playfield - 2)
                                    + "+"
                                    + self.movptr(self.valdict[a])
                                    + "-"
                                    + "]"
                                    + self.movptr(self.playfield - 2)
                                    + "["
                                    + self.movptr(self.valdict[b])
                                    + "["
                                    + self.movptr(self.valdict[a])
                                    + "+"
                                    + self.movptr(self.playfield - 1)
                                    + "+"
                                    + self.movptr(self.valdict[b])
                                    + "-"
                                    + "]"
                                    + self.movptr(self.playfield - 1)
                                    + "["
                                    + self.movptr(self.valdict[b])
                                    + "+"
                                    + self.movptr(self.playfield - 1)
                                    + "-"
                                    + "]"
                                    + self.movptr(self.playfield - 2)
                                    + "-"
                                    + "]"
                                )
                            else:
                                raise CompilationError(f"Variable '{b}' not found")
                    else:
                        raise CompilationError(f"Variable '{a}' not found")
            elif code.startswith("lt("):
                expr = code[3:-1]
                w = expr.split(",")
                if len(w) != 2:
                    raise CompilationError("lt() needs 2 arguments")
                else:
                    a, b = w[0], w[1]
                    tmppos = self.ptr
                    if a in self.valdict:
                        post = False
                        if b.isdigit():
                            self.bf += self.movptr(self.playfield - 1) + "+" * int(b)
                            b = self.playfield - 1
                            post = True
                        else:
                            if b in self.valdict:
                                b = self.valdict[b]
                            else:
                                raise CompilationError(f"Variable '{b}' not found")
                        self.bf += (
                            self.movptr(2)
                            + "["
                            + "-"
                            + "]"
                            + self.movptr(0)
                            + "["
                            + "-"
                            + "]"
                            + self.movptr(1)
                            + "["
                            + "-"
                            + "]"
                            + ">"
                            + "["
                            + "-"
                            + "]"
                            + "+"
                            + ">"
                            + "["
                            + "-"
                            + "]"
                            + "<"
                            + "<"
                            + self.movptr(b)
                            + "["
                            + self.movptr(0)
                            + "+"
                            + self.movptr(1)
                            + "+"
                            + self.movptr(b)
                            + "-"
                            + "]"
                            + self.movptr(0)
                            + "["
                            + self.movptr(b)
                            + "+"
                            + self.movptr(0)
                            + "-"
                            + "]"
                            + self.movptr(self.valdict[a])
                            + "["
                            + self.movptr(0)
                            + "+"
                            + self.movptr(self.valdict[a])
                            + "-"
                            + "]"
                            + "+"
                            + self.movptr(1)
                            + "["
                            + ">"
                            + "-"
                            + "]"
                            + ">"
                            + "["
                            + "<"
                            + self.movptr(self.valdict[a])
                            + "-"
                            + self.movptr(0)
                            + "["
                            + "-"
                            + "]"
                            + self.movptr(1)
                            + ">"
                            + "-"
                            + ">"
                            + "]"
                            + "<"
                            + "+"
                            + "<"
                            + self.movptr(0)
                            + "["
                            + self.movptr(1)
                            + "-"
                            + "["
                            + ">"
                            + "-"
                            + "]"
                            + ">"
                            + "["
                            + "<"
                            + self.movptr(self.valdict[a])
                            + "-"
                            + self.movptr(0)
                            + "["
                            + "-"
                            + "]"
                            + "+"
                            + self.movptr(1)
                            + ">"
                            + "-"
                            + ">"
                            + "]"
                            + "<"
                            + "+"
                            + "<"
                            + self.movptr(0)
                            + "-"
                            + "]"
                        )  # https://esolangs.org/wiki/Brainfuck_algorithms#x%C2%B4_=_x_%3C_y
                        if post:
                            self.bf += self.movptr(b) + "[-]"
                    else:
                        raise CompilationError(f"Variable '{a}' not found")
            elif code.startswith("le("):
                expr = code[3:-1]
                w = expr.split(",")
                if len(w) != 2:
                    raise CompilationError("le() needs 2 arguments")
                else:
                    a, b = w[0], w[1]
                    tmppos = self.ptr
                    if a in self.valdict:
                        post = False
                        if b.isdigit():
                            self.bf += self.movptr(self.playfield - 1) + "+" * int(b)
                            b = self.playfield - 1
                            post = True
                        else:
                            if b in self.valdict:
                                b = self.valdict[b]
                            else:
                                raise CompilationError(f"Variable '{b}' not found")
                        self.bf += (
                            self.movptr(2)
                            + "["
                            + "-"
                            + "]"
                            + self.movptr(0)
                            + "["
                            + "-"
                            + "]"
                            + self.movptr(1)
                            + "["
                            + "-"
                            + "]"
                            + ">"
                            + "["
                            + "-"
                            + "]"
                            + "+"
                            + ">"
                            + "["
                            + "-"
                            + "]"
                            + "<"
                            + "<"
                            + self.movptr(b)
                            + "["
                            + self.movptr(0)
                            + "+"
                            + self.movptr(1)
                            + "+"
                            + self.movptr(b)
                            + "-"
                            + "]"
                            + self.movptr(1)
                            + "["
                            + self.movptr(b)
                            + "+"
                            + self.movptr(1)
                            + "-"
                            + "]"
                            + self.movptr(self.valdict[a])
                            + "["
                            + self.movptr(1)
                            + "+"
                            + self.movptr(self.valdict[a])
                            + "-"
                            + "]"
                            + self.movptr(1)
                            + "["
                            + ">"
                            + "-"
                            + "]"
                            + ">"
                            + "["
                            + "<"
                            + self.movptr(self.valdict[a])
                            + "-"
                            + self.movptr(0)
                            + "["
                            + "-"
                            + "]"
                            + self.movptr(1)
                            + ">"
                            + "-"
                            + ">"
                            + "]"
                            + "<"
                            + "+"
                            + "<"
                            + self.movptr(0)
                            + "["
                            + self.movptr(1)
                            + "-"
                            + "["
                            + ">"
                            + "-"
                            + "]"
                            + ">"
                            + "["
                            + "<"
                            + self.movptr(self.valdict[a])
                            + "+"
                            + self.movptr(0)
                            + "["
                            + "-"
                            + "]"
                            + "+"
                            + self.movptr(1)
                            + ">"
                            + "-"
                            + ">"
                            + "]"
                            + "<"
                            + "+"
                            + "<"
                            + self.movptr(0)
                            + "-"
                            + "]"
                        )  # https://esolangs.org/wiki/Brainfuck_algorithms#x%C2%B4_=_x_%3C=_y
                        if post:
                            self.bf += self.movptr(b) + "[-]"
                    else:
                        raise CompilationError(f"Variable '{a}' not found")
            elif code.startswith("gt("):
                expr = code[3:-1]
                w = expr.split(",")
                if len(w) != 2:
                    raise CompilationError("gt() needs 2 arguments")
                else:
                    a, b = w[0], w[1]
                    tmppos = self.ptr
                    if a in self.valdict:
                        post = False
                        tb = None
                        if b.isdigit():
                            self.bf += self.movptr(self.playfield - 1) + "+" * int(b)
                            b = self.playfield - 1
                            post = True
                        else:
                            if b in self.valdict:
                                self.bf += (
                                    self.movptr(self.valdict[b])
                                    + "["
                                    + self.movptr(self.playfield - 1)
                                    + "+"
                                    + self.movptr(self.playfield - 2)
                                    + "+"
                                    + self.movptr(self.valdict[b])
                                    + "-]"
                                )
                                tb = self.valdict[b]
                                b = self.playfield - 1
                            else:
                                raise CompilationError(f"Variable '{b}' not found")
                        self.bf += (
                            self.movptr(2)
                            + "["
                            + "-"
                            + "]"
                            + self.movptr(0)
                            + "["
                            + "-"
                            + "]"
                            + self.movptr(1)
                            + "["
                            + "-"
                            + "]"
                            + ">"
                            + "["
                            + "-"
                            + "]"
                            + "+"
                            + ">"
                            + "["
                            + "-"
                            + "]"
                            + "<"
                            + "<"
                            + self.movptr(self.valdict[a])
                            + "["
                            + self.movptr(0)
                            + "+"
                            + self.movptr(1)
                            + "+"
                            + self.movptr(self.valdict[a])
                            + "-"
                            + "]"
                            + self.movptr(0)
                            + "["
                            + self.movptr(self.valdict[a])
                            + "+"
                            + self.movptr(0)
                            + "-"
                            + "]"
                            + self.movptr(b)
                            + "["
                            + self.movptr(0)
                            + "+"
                            + self.movptr(b)
                            + "-"
                            + "]"
                            + "+"
                            + self.movptr(1)
                            + "["
                            + ">"
                            + "-"
                            + "]"
                            + ">"
                            + "["
                            + "<"
                            + self.movptr(b)
                            + "-"
                            + self.movptr(0)
                            + "["
                            + "-"
                            + "]"
                            + self.movptr(1)
                            + ">"
                            + "-"
                            + ">"
                            + "]"
                            + "<"
                            + "+"
                            + "<"
                            + self.movptr(0)
                            + "["
                            + self.movptr(1)
                            + "-"
                            + "["
                            + ">"
                            + "-"
                            + "]"
                            + ">"
                            + "["
                            + "<"
                            + self.movptr(b)
                            + "-"
                            + self.movptr(0)
                            + "["
                            + "-"
                            + "]"
                            + "+"
                            + self.movptr(1)
                            + ">"
                            + "-"
                            + ">"
                            + "]"
                            + "<"
                            + "+"
                            + "<"
                            + self.movptr(0)
                            + "-"
                            + "]"
                        )  # https://esolangs.org/wiki/Brainfuck_algorithms#x%C2%B4_=_x_%3C_y
                        self.bf += (
                            self.movptr(self.valdict[a])
                            + "[-]"
                            + self.movptr(b)
                            + "["
                            + self.movptr(self.valdict[a])
                            + "+"
                            + self.movptr(b)
                            + "-]"
                        )
                        if not post:
                            self.bf += (
                                self.movptr(self.playfield - 2)
                                + "["
                                + self.movptr(tb)
                                + "+"
                                + self.movptr(self.playfield - 2)
                                + "-]"
                            )
                    else:
                        raise CompilationError(f"Variable '{a}' not found")
            elif code.startswith("ge("):
                expr = code[3:-1]
                w = expr.split(",")
                if len(w) != 2:
                    raise CompilationError("gt() needs 2 arguments")
                else:
                    a, b = w[0], w[1]
                    tmppos = self.ptr
                    if a in self.valdict:
                        post = False
                        tb = None
                        if b.isdigit():
                            self.bf += self.movptr(self.playfield - 1) + "+" * int(b)
                            b = self.playfield - 1
                            post = True
                        else:
                            if b in self.valdict:
                                self.bf += (
                                    self.movptr(self.valdict[b])
                                    + "["
                                    + self.movptr(self.playfield - 1)
                                    + "+"
                                    + self.movptr(self.playfield - 2)
                                    + "+"
                                    + self.movptr(self.valdict[b])
                                    + "-]"
                                )
                                tb = self.valdict[b]
                                b = self.playfield - 1
                            else:
                                raise CompilationError(f"Variable '{b}' not found")
                        self.bf += (
                            self.movptr(2)
                            + "["
                            + "-"
                            + "]"
                            + self.movptr(0)
                            + "["
                            + "-"
                            + "]"
                            + self.movptr(1)
                            + "["
                            + "-"
                            + "]"
                            + ">"
                            + "["
                            + "-"
                            + "]"
                            + "+"
                            + ">"
                            + "["
                            + "-"
                            + "]"
                            + "<"
                            + "<"
                            + self.movptr(self.valdict[a])
                            + "["
                            + self.movptr(0)
                            + "+"
                            + self.movptr(1)
                            + "+"
                            + self.movptr(self.valdict[a])
                            + "-"
                            + "]"
                            + self.movptr(1)
                            + "["
                            + self.movptr(self.valdict[a])
                            + "+"
                            + self.movptr(1)
                            + "-"
                            + "]"
                            + self.movptr(b)
                            + "["
                            + self.movptr(1)
                            + "+"
                            + self.movptr(b)
                            + "-"
                            + "]"
                            + self.movptr(1)
                            + "["
                            + ">"
                            + "-"
                            + "]"
                            + ">"
                            + "["
                            + "<"
                            + self.movptr(b)
                            + "-"
                            + self.movptr(0)
                            + "["
                            + "-"
                            + "]"
                            + self.movptr(1)
                            + ">"
                            + "-"
                            + ">"
                            + "]"
                            + "<"
                            + "+"
                            + "<"
                            + self.movptr(0)
                            + "["
                            + self.movptr(1)
                            + "-"
                            + "["
                            + ">"
                            + "-"
                            + "]"
                            + ">"
                            + "["
                            + "<"
                            + self.movptr(b)
                            + "+"
                            + self.movptr(0)
                            + "["
                            + "-"
                            + "]"
                            + "+"
                            + self.movptr(1)
                            + ">"
                            + "-"
                            + ">"
                            + "]"
                            + "<"
                            + "+"
                            + "<"
                            + self.movptr(0)
                            + "-"
                            + "]"
                        )  # https://esolangs.org/wiki/Brainfuck_algorithms#x%C2%B4_=_x_%3C=_y
                        self.bf += (
                            self.movptr(self.valdict[a])
                            + "[-]"
                            + self.movptr(b)
                            + "["
                            + self.movptr(self.valdict[a])
                            + "+"
                            + self.movptr(b)
                            + "-]"
                        )
                        if not post:
                            self.bf += (
                                self.movptr(self.playfield - 2)
                                + "["
                                + self.movptr(tb)
                                + "+"
                                + self.movptr(self.playfield - 2)
                                + "-]"
                            )
                    else:
                        raise CompilationError(f"Variable '{a}' not found")
            elif code.startswith("eq("):
                expr = code[3:-1]
                w = expr.split(",")
                if len(w) != 2:
                    raise CompilationError("eq() needs 2 arguments")
                else:
                    a, b = w[0], w[1]
                    tmppos = self.ptr
                    if a in self.valdict:
                        post = False
                        if b.isdigit():
                            self.bf += self.movptr(self.playfield - 3) + "+" * int(b)
                            b = self.playfield - 3
                            post = True
                        else:
                            if b in self.valdict:
                                b = self.valdict[b]
                            else:
                                raise CompilationError(f"Variable '{b}' not found")
                        self.bf += (
                            self.movptr(self.playfield - 1)
                            + "["
                            + "-"
                            + "]"
                            + self.movptr(self.playfield - 2)
                            + "["
                            + "-"
                            + "]"
                            + self.movptr(self.valdict[a])
                            + "["
                            + self.movptr(self.playfield - 2)
                            + "+"
                            + self.movptr(self.valdict[a])
                            + "-"
                            + "]"
                            + "+"
                            + self.movptr(b)
                            + "["
                            + self.movptr(self.playfield - 2)
                            + "-"
                            + self.movptr(self.playfield - 1)
                            + "+"
                            + self.movptr(b)
                            + "-"
                            + "]"
                            + self.movptr(self.playfield - 1)
                            + "["
                            + self.movptr(b)
                            + "+"
                            + self.movptr(self.playfield - 1)
                            + "-"
                            + "]"
                            + self.movptr(self.playfield - 2)
                            + "["
                            + self.movptr(self.valdict[a])
                            + "-"
                            + self.movptr(self.playfield - 2)
                            + "["
                            + "-"
                            + "]"
                            + "]"
                        )  # https://esolangs.org/wiki/Brainfuck_algorithms#x%C2%B4_=_x_==_y
                        if post:
                            self.bf += self.movptr(b) + "[-]"
                    else:
                        raise CompilationError(f"Variable '{a}' not found")
            elif code.startswith("ne("):
                expr = code[3:-1]
                w = expr.split(",")
                if len(w) != 2:
                    raise CompilationError("ne() needs 2 arguments")
                else:
                    a, b = w[0], w[1]
                    tmppos = self.ptr
                    if a in self.valdict:
                        post = False
                        if b.isdigit():
                            self.bf += self.movptr(self.playfield - 3) + "+" * int(b)
                            b = self.playfield - 3
                            post = True
                        else:
                            if b in self.valdict:
                                b = self.valdict[b]
                            else:
                                raise CompilationError(f"Variable '{b}' not found")
                        self.bf += (
                            self.movptr(self.playfield - 1)
                            + "["
                            + "-"
                            + "]"
                            + self.movptr(self.playfield - 2)
                            + "["
                            + "-"
                            + "]"
                            + self.movptr(self.valdict[a])
                            + "["
                            + self.movptr(self.playfield - 2)
                            + "+"
                            + self.movptr(self.valdict[a])
                            + "-"
                            + "]"
                            + self.movptr(b)
                            + "["
                            + self.movptr(self.playfield - 2)
                            + "-"
                            + self.movptr(self.playfield - 1)
                            + "+"
                            + self.movptr(b)
                            + "-"
                            + "]"
                            + self.movptr(self.playfield - 1)
                            + "["
                            + self.movptr(b)
                            + "+"
                            + self.movptr(self.playfield - 1)
                            + "-"
                            + "]"
                            + self.movptr(self.playfield - 2)
                            + "["
                            + self.movptr(self.valdict[a])
                            + "+"
                            + self.movptr(self.playfield - 2)
                            + "["
                            + "-"
                            + "]"
                            + "]"
                        )  # https://esolangs.org/wiki/Brainfuck_algorithms#x%C2%B4_=_x_!=_y
                        if post:
                            self.bf += self.movptr(b) + "[-]"
                    else:
                        raise CompilationError(f"Variable '{a}' not found")
            elif code.startswith("div("):
                expr = code[4:-1]
                w = expr.split(",")
                if len(w) != 2:
                    raise CompilationError("div() needs 2 arguments")
                else:
                    a, b = w[0], w[1]
                    if a in self.valdict:
                        self.bf += (
                            self.movptr(self.valdict[a])
                            + "["
                            + self.movptr(1)
                            + "+"
                            + self.movptr(self.valdict[a])
                            + "-]"
                        )
                        if b.isdigit():
                            self.bf += self.movptr(2) + "[-]+" * int(b)
                            post = False
                        else:
                            if b in self.valdict:
                                self.bf += (
                                    self.movptr(2)
                                    + "[-]"
                                    + self.movptr(self.valdict[b])
                                    + "["
                                    + self.movptr(2)
                                    + "+"
                                    + self.movptr(self.playfield - 1)
                                    + "+"
                                    + self.movptr(self.valdict[b])
                                    + "-]"
                                )
                                post = True
                            else:
                                raise CompilationError(f"Variable '{b}' not found")
                        self.bf += (
                            self.movptr(3)
                            + "[-]+"
                            + self.movptr(4)
                            + "[-]"
                            + self.movptr(5)
                            + "[-]"
                            + self.movptr(6)
                            + "[-]"
                            + self.movptr(1)
                            + "[->-[>+>>]>[[-<+>]+>+>>]<<<<<]"
                            + self.movptr(2)
                            + "[-]"
                            + self.movptr(3)
                            + "[-]"
                            + self.movptr(4)
                            + "["
                            + self.movptr(self.valdict[a])
                            + "+"
                            + self.movptr(4)
                            + "-]"
                        )  # https://esolangs.org/wiki/Brainfuck_algorithms#Fixed_Version
                        if post:
                            self.bf += (
                                self.movptr(self.playfield - 1)
                                + "["
                                + self.movptr(self.valdict[b])
                                + "+"
                                + self.movptr(self.playfield - 1)
                                + "-]"
                            )
                    else:
                        raise CompilationError(f"Variable '{a}' not found")
            elif code.startswith("mod("):
                expr = code[4:-1]
                w = expr.split(",")
                if len(w) != 2:
                    raise CompilationError("mod() needs 2 arguments")
                else:
                    a, b = w[0], w[1]
                    if a in self.valdict:
                        self.bf += (
                            self.movptr(self.valdict[a])
                            + "["
                            + self.movptr(1)
                            + "+"
                            + self.movptr(self.valdict[a])
                            + "-]"
                        )
                        if b.isdigit():
                            self.bf += self.movptr(3) + "[-]" + "+" * int(b)
                            post = False
                        else:
                            if b in self.valdict:
                                self.bf += (
                                    self.movptr(3)
                                    + "[-]"
                                    + self.movptr(self.valdict[b])
                                    + "["
                                    + self.movptr(3)
                                    + "+"
                                    + self.movptr(self.playfield - 1)
                                    + "+"
                                    + self.movptr(self.valdict[b])
                                    + "-]"
                                )
                                post = True
                            else:
                                raise CompilationError(f"Variable '{b}' not found")
                        self.bf += (
                            self.movptr(1)
                            + "#[>+>->+<[>]>[<+>-]<<[<]>-]"
                            + self.movptr(2)
                            + "[-]"
                            + self.movptr(3)
                            + "[-]"
                            + self.movptr(4)
                            + "["
                            + self.movptr(self.valdict[a])
                            + "+"
                            + self.movptr(4)
                            + "-]"
                        )  # https://esolangs.org/wiki/Brainfuck_algorithms#Modulus_algorithm
                        if post:
                            self.bf += (
                                self.movptr(self.playfield - 1)
                                + "["
                                + self.movptr(self.valdict[b])
                                + "+"
                                + self.movptr(self.playfield - 1)
                                + "-]"
                            )
                    else:
                        raise CompilationError(f"Variable '{a}' not found")
            elif code.startswith("print("):
                if not (code.endswith(")")):
                    raise CompilationError("Unmatched bracket")
                s = code[6:-1]
                tmppos = self.ptr
                self.bf += self.movptr(self.playfield - 2)
                for i in s:
                    if ord(i) > 255:
                        raise CompilationError("print() only supports ASCII")
                    else:
                        if not self.force_trivial_literals:
                            self.bf += getstr(ord(i)) + "." + "[-]"
                        else:
                            self.bf += "+" * ord(i) + "." + "[-]"
                self.bf += self.movptr(tmppos)
            elif code.startswith("ptr("):
                if not (code.endswith(")")):
                    raise CompilationError("Unmatched bracket")
                a, b = code[4:-1].split(",")
                if a not in self.valdict:
                    raise CompilationError(f"Variable '{a}' not found")
                if b not in self.valdict:
                    raise CompilationError(f"Variable '{b}' not found")
                self.bf += self.movptr(self.valdict[b]) + getstr(self.valdict[a])
            elif code.startswith("bf "):
                self.bf += code[4:-1]
            elif code.startswith("ref("):
                if not (code.endswith(")")):
                    raise CompilationError("Unmatched bracket")
                a, b = code[4:-1].split(",")
                if a not in self.valdict:
                    raise CompilationError(f"Variable '{a}' not found")
                if b.isdigit():
                    b = int(b) * 2 + self.playfield
                    self.bf += (
                        self.movptr(0)
                        + "[-]"
                        + self.movptr(b)
                        + "["
                        + self.movptr(0)
                        + "+"
                        + self.movptr(1)
                        + "+"
                        + self.movptr(b)
                        + "-]"
                        + self.movptr(self.valdict[a])
                        + "[-]"
                        + self.movptr(0)
                        + "["
                        + self.movptr(self.valdict[a])
                        + "+"
                        + self.movptr(0)
                        + "-"
                        + "]"
                        + self.movptr(1)
                        + "["
                        + self.movptr(b)
                        + "+"
                        + self.movptr(1)
                        + "-]"
                    )
                else:
                    if b not in self.valdict:
                        raise CompilationError(f"Variable '{b}' not found")
                    else:
                        self.bf += (
                            self.movptr(self.valdict[a])
                            + "[-]"
                            + self.movptr(self.playfield - 4)
                            + "[-]"
                            + self.movptr(self.valdict[b])
                            + "["
                            + self.movptr(self.playfield - 2)
                            + "+"
                            + self.movptr(self.playfield - 8)
                            + "+"
                            + self.movptr(self.valdict[b])
                            + "-]"
                            + self.movptr(self.playfield - 5)
                            + "[-]++"
                            + self.movptr(self.playfield - 1)
                            + "[-]+"
                            + self.movptr(self.playfield - 2)
                            + "-" * (self.playfield - 2)
                            + "["
                            + self.movptr(self.playfield - 1)
                            + "-[+>>-]>>[-]+<<--[++<<--]++>>>>"
                            + self.movptr(self.playfield - 2)
                            + "-]"  #
                            + self.movptr(self.playfield - 1)
                            + "-[+>>-]+<[>--[++<<--]++<+>>>>>-[+>>-]+<-]>--[++<<--]++>>>>"
                            + self.movptr(self.playfield - 8)
                            + "["
                            + self.movptr(self.valdict[b])
                            + "+"
                            + self.movptr(self.playfield - 8)
                            + "-]"
                            + self.movptr(self.playfield - 6)
                            + "["
                            + self.movptr(self.valdict[a])
                            + "+"
                            + self.movptr(self.playfield - 1)
                            + "-[+>>-]+<+>--[++<<--]++>>>>"
                            + self.movptr(self.playfield - 6)
                            + "-]"
                        )
            elif code.startswith("set("):
                if not (code.endswith(")")):
                    raise CompilationError("Unmatched bracket")
                a, b = code[4:-1].split(",")
                if not a.isdigit():
                    if a not in self.valdict:
                        raise CompilationError(f"Variable '{a}' not found")
                    else:
                        self.bf += (
                            self.movptr(self.playfield - 11)
                            + "[-]"
                            + self.movptr(self.playfield - 10)
                            + "[-]"
                            + self.movptr(self.valdict[a])
                            + "["
                            + self.movptr(self.playfield - 11)
                            + "+"
                            + self.movptr(self.playfield - 10)
                            + "+"
                            + self.movptr(self.valdict[a])
                            + "-]"
                            + self.movptr(self.playfield - 11)
                            + "["
                            + self.movptr(self.valdict[a])
                            + "+"
                            + self.movptr(self.playfield - 11)
                            + "-]"
                        )
                else:
                    self.bf += self.movptr(self.playfield - 10) + "[-]" + getstr(int(a))
                if b.isdigit():
                    b = b = int(b) * 2 + self.playfield
                    self.bf += (
                        self.movptr(b)
                        + "[-]"
                        + self.movptr(self.playfield - 10)
                        + "["
                        + self.movptr(b)
                        + "+"
                        + self.movptr(self.playfield - 10)
                        + "-]"
                    )
                else:
                    if b not in self.valdict:
                        raise CompilationError(f"Variable '{b}' not found")
                    else:
                        self.bf += (
                            self.movptr(self.playfield - 4)
                            + "[-]"
                            + self.movptr(self.valdict[b])
                            + "["
                            + self.movptr(self.playfield - 2)
                            + "+"
                            + self.movptr(self.playfield - 8)
                            + "+"
                            + self.movptr(self.valdict[b])
                            + "-]"
                            + self.movptr(self.playfield - 5)
                            + "[-]++"
                            + self.movptr(self.playfield - 1)
                            + "[-]+"
                            + self.movptr(self.playfield - 2)
                            + "-" * (self.playfield - 2)
                            + "["
                            + self.movptr(self.playfield - 1)
                            + "-[+>>-]>>[-]+<<--[++<<--]++>>>>"
                            + self.movptr(self.playfield - 2)
                            + "-]"
                            + self.movptr(self.playfield - 1)
                            + "-[+>>-]+<[-]>--[++<<--]++<<<<<[>>>>>>>>>-[+>>-]+<+>--[++<<--]++<<<<<-]>>>>>>>>>"
                            + self.movptr(self.playfield - 8)
                            + "["
                            + self.movptr(self.valdict[b])
                            + "+"
                            + self.movptr(self.playfield - 8)
                            + "-]"
                        )
            elif code.startswith("struct "):
                if len(code[7:].split("(")) != 2:
                    raise CompilationError("Incorrect syntax for struct definition")
                struct_name = code[7:].split("(")[0]
                if not (code.endswith(")")):
                    raise CompilationError("Unmatched bracket")
                struct_attr = code[7:].split("(")[-1][:-1].split(",")
                if struct_name in self.struct_table:
                    raise CompilationError(f"Struct '{struct_name}' has been defined before")
                struct_attrs = []
                for i in struct_attr:
                    if ":" in i:
                        if i.count(":") != 1:
                            raise CompilationError(
                                f"Struct members must have at most one type"
                            )
                        struct_attrs.append(tuple(i.split(":")))
                    else:
                        struct_attrs.append((i, ""))
                self.struct_table[struct_name] = struct_attrs
            elif code.startswith("declare "):
                if len(code.split()) != 3:
                    raise CompilationError("Incorrect syntax for struct variable definition")
                _, struct_type, struct_name = code.split()
                if struct_name.startswith("__"):
                    struct_name = self.decorate_var(struct_name)
                struct_attrs = self.get_struct_members(struct_type)
                for i in struct_attrs:
                    if struct_name + i in self.valdict:
                        raise CompilationError(
                            f"Struct variable '{struct_name}' has been defined before"
                        )
                    self.bf += self.movptr(self.mem)
                    self.valdict[struct_name + i] = self.mem
                    self.mem += 2
            else:
                if code:
                    raise CompilationError("Unrecognized syntax")

    def join_semantically(self, strings):
        res = strings[0]
        for i, j in enumerate(strings):
            if i == len(strings) - 1:
                break
            if is_ident(j[-1]) and is_ident(strings[i + 1][0]):
                res += " " + strings[i + 1]
            else:
                res += strings[i + 1]
        return res

    def opt(self, prog):
        """Finally optimization!"""
        curch = ""
        curnum = 0
        temp = []
        prog += "@"
        for i in prog:
            if i == curch:
                curnum += 1
            else:
                curnum += 1
                temp.append((curnum, curch))
                curch = i
                curnum = 0
        temp.append(("_", 0))
        out = ""
        dct = {"+": "-", ">": "<", "-": "+", "<": ">"}
        curch = ""
        curnum = 0
        for i, j in temp:
            if j in dct:
                if curch in dct and j == dct[curch]:
                    curnum -= i
                    if curnum < 0:
                        curch = dct[curch]
                        curnum = -curnum
                else:
                    out += curch * curnum
                    if curch != j:
                        curnum = 0
                    curnum = i
                    curch = j
            else:
                if curch:
                    out += curch * curnum
                curch = ""
                out += j * i
        return out.rstrip("+-><")

    def expand(self, prog, byte):
        """Expand program"""
        if byte not in (1, 2, 4):
            raise ValueError("Byte should by 1, 2, or 4, not {}".format(byte))
        res = "" if byte != 4 else ">"
        for i in prog:
            if i in expanders[byte]:
                res += expanders[byte][i]
            else:
                res += i
        return res

    def getmacros(self, prog):
        macros = {}
        macro = []
        no_macro = []
        macro_name = ""
        for i in prog.split("\n"):
            i, o = self.undecorate(i.strip())
            if i == "endmacro":
                macros[macro_name] = macro
                macro_name = ""
                macro = []
                continue
            if macro_name:
                macro.append(i + (";" + o + ";" if o else ""))
                continue
            y = i
            while "  " in y:
                y = y.replace("  ", " ")
            y, k = y[: y.find(" ")], y[y.find(" ") :].replace(" ", "")
            if y == "macro":
                if not k.startswith("$"):
                    raise SyntaxError("Macros must start with '$'")
                macro_name = k
            else:
                no_macro.append(i + (";" + o + ";" if o else ""))
        return (macros, "\n".join(no_macro))

    def decorate(self, prog, library_name):
        if library_name not in self.uuid_dict:
            self.uuid_dict[library_name] = str(uuid4()).replace("-", "_")
        return [i + ";" + self.uuid_dict[library_name] + ";" for i in prog]

    def undecorate(self, prog):
        if prog.count(";") >= 2 and prog[-1] == ";":
            return ";".join(prog.split(";")[:-2]), prog.split(";")[-2]
        else:
            return prog, ""

    def preprocess_libraries(self, prog):
        flag = False
        res = []
        for i in prog.split("\n"):
            i = i.strip()
            if i and i[0] == "?":
                if (
                    i[1:].strip().split(";")[0] in self.library_dict
                ):  # One library should only be included once
                    continue
                try:
                    with open(i[1:].strip().split(";")[0], "r") as f:
                        c = f.read().split("\n")
                    self.library_dict[i[1:].strip().split(";")[0]] = self.decorate(
                        c, i[1:].strip().split(";")[0]
                    )
                    res += self.library_dict[i[1:].strip().split(";")[0]]
                except FileNotFoundError:
                    try:
                        with open(
                            os.path.join(
                                os.path.dirname(__file__),
                                "stdlib",
                                i[1:].strip().split(";")[0],
                            ),
                            "r",
                        ) as f:
                            c = f.read().split("\n")
                        self.library_dict[i[1:].strip().split(";")[0]] = self.decorate(
                            c, i[1:].strip().split(";")[0]
                        )
                        res += self.library_dict[i[1:].strip().split(";")[0]]
                    except:
                        raise FileNotFoundError(
                            f"Library {i[1:].strip().split(';')[0]} not found"
                        )
                flag = True
            else:
                res.append(i)
        return flag, "\n".join(res)

    def can_be_preprocessed(self, prog):
        macros, no_macro = self.getmacros(prog)
        if macros:
            return True
        for i in no_macro.split("\n"):
            if i.startswith("$"):
                return True
        return False

    def preprocess(self, macros, no_macro):
        """Preprocess macros"""
        res = []
        for i in no_macro.split("\n"):
            i = i.split("#")[0].strip()
            if i.startswith("$"):
                i, i_name = self.undecorate(i)
                if "(" not in i:
                    res += macros[i]
                else:
                    mac_name, mac_args = i[: i.find("(")], i[i.find("(") :]
                    for name, info in macros.items():
                        if name.startswith(mac_name + "("):
                            _args = name[name.find("(") :]
                            args1, args2 = mac_args[1:-1].split(","), _args[1:-1].split(
                                ","
                            )
                            if len(args1) != len(args2):
                                raise SyntaxError("Argument table length wrong")
                            for j in info:
                                if j.strip().startswith(
                                    "print("
                                ) or j.strip().startswith("bf "):
                                    res.append(j)
                                else:
                                    t = j
                                    temp, tmp2, tmp3 = t.split("\n"), [], []
                                    for _i in temp:
                                        xx, yy = self.undecorate(_i)
                                        tmp2.append(yy)
                                        tmp3.append(xx)
                                    t = "\n".join(tmp3)
                                    for _i, _j in zip(args2, args1):
                                        if _j.startswith("__"):
                                            self.current_file_decorator = i_name
                                            _j = self.decorate_var(_j)
                                        t = re.sub("\\b" + re.escape(_i) + "\\b", _j, t)
                                    result = []
                                    for _i, _j in enumerate(t.split("\n")):
                                        result.append(
                                            _j
                                            + (";" + tmp2[_i] + ";" if tmp2[_i] else "")
                                        )
                                    res.append("\n".join(result))
                            break
            else:
                res.append(i)
        return "\n".join(res)

    def compile(self, prog, byte=1):
        """Compiles BFFuck programs into brainfuck"""
        flag, prog = self.preprocess_libraries(prog)
        while flag:
            flag, prog = self.preprocess_libraries(prog)
        all_macros = {}
        while self.can_be_preprocessed(prog):
            macros, no_macro = self.getmacros(prog)
            for i, j in macros.items():
                all_macros[i] = j
            prog = self.preprocess(all_macros, no_macro)
        for i in prog.split("\n"):
            if len(i.strip()) == 0:
                continue
            if i.strip().startswith("print(") or i.strip().startswith("bf "):
                clean = i.strip()  # Print and bf need to preserve whitespaces
            else:
                clean = self.join_semantically(i.split()).split("#")[0]
            self.program(clean)
        return self.opt(self.expand(self.opt(self.bf), byte))


# bcompile, a shortcut for BFFuck().compile
bcompile = lambda *_, **__: BFFuck(**__).compile(*_)
