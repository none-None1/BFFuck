[![Downloads](https://static.pepy.tech/badge/bffuck)](https://pepy.tech/project/bffuck) [![Downloads](https://static.pepy.tech/badge/bffuck/month)](https://pepy.tech/project/bffuck) [![Downloads](https://static.pepy.tech/badge/bffuck/week)](https://pepy.tech/project/bffuck)

# BFFuck
 Makes brainfucking easier

The tools is an esoteric language that compiles to brainfuck, using algorithms in [brainfuck algorithms](https://esolangs.org/wiki/Brainfuck_algorithms).

### Usage:
Run this in Python:
```python
from bffuck import BFFuck
bff=BFFuck()
bf=bff.compile('Your code')
```

Alternatively, you can use the `bcompile` shortcut introduced in BFFuck 3.3.0:
```python
from bffuck import bcompile
bf=bcompile('Your code')
# Keyword arguments will be passed to BFFuck()
# while positional ones will be passed to .compile()
```

Note that if a BFFuck object is created and used, its state will change and therefore cannot compile another program.
### Syntax
BFFuck currently supports the following syntax:

Comment:
```
# Comment
```
Raw brainfuck code injection:
```
bf "BF code" # Raw BF code injection
```
Variable definition:
```text
<variable 1>=<variable 2>
or
<variable>=<number>
```
Variables that start with `__` are private variables. Private variables in one file can't be accessed by another
(Even if a macro in that file is used). This is implemented through a line decoration technique which renames `__<var>`
to `_private_<UUID>__<var>`. 

Move instruction:
```text
a->b
b<-a
# These two do the same thing:
# They move the value of a to b (overwriting b's value, and make a 0)
# The same as a=b<LF>b=0, but does point-to-point movement between *existing variables*
# so it's both shorter and faster
```

Pointer-moving command:
```text
moveto(a) # Move pointer to the address of variable a
# Useful with raw brainfuck code generation when interpreting in extensions of brainfuck 
```

Addition:
```text
add(x,<number>)
or
add(x,<variable>)
```

Subtraction:
```
sub(x,<number>)
or
sub(x,<variable>)
```

Multiplication:
```
mul(x,<number>)
or
mul(x,<variable>)
```

Floor division:
```
div(x,<number>)
or
div(x,<variable>)
```

Modulo:
```
mod(x,<number>)
or
mod(x,<variable>)
```

While loop:
```text
while(<variable or number>)
CODE
endwhile
```

I/O:
```text
<variable>=in # Reads <variable> as decimal integer
<variable>=inc # Reads <variable> as ASCII character
out(<variable or number>) # Outputs <variable> as decimal integer
outc(<variable or number>) # Outputs <variable> as ASCII character
```

String output shortcut:
```text
print(STRING) # Without quotes
# For instance
print(Hello World!)
```

If statement:
```text
if(<variable or number>)
CODE
endif

if(<variable or number>)
CODE1
else
CODE2
endif
```

Comparison:
```text
lt(x,<number>) # Compares x and the variable or number, if x is less than the variable or number, set x to 1, otherwise 0
or
lt(x,<variable>)

le(x,<number>) # Compares x and the variable or number, if x is less than or equal to the variable or number, set x to 1, otherwise 0
or
le(x,<variable>)

gt(x,<number>) # Compares x and the variable or number, if x is greater than the variable or number, set x to 1, otherwise 0
or
gt(x,<variable>)

ge(x,<number>) # Compares x and the variable or number, if x is greater than or equal to the variable or number, set x to 1, otherwise 0
or
ge(x,<variable>)

eq(x,<number>) # Compares x and the variable or number, if x is equal to the variable or number, set x to 1, otherwise 0
or
eq(x,<variable>)

ne(x,<number>) # Compares x and the variable or number, if x is not equal to the variable or number, set x to 1, otherwise 0
or
ne(x,<variable>)
```

Macros:
```text
macro $<name> # Macro with no arguments
CODE
endmacro

macro $<name>(<arg1>,<arg2>,...) # Macro with arguments
CODE
endmacro

$<name> # Using a macro with no arguments
$<name>(<arg1>,<arg2>,...) # Using a macro with arguments
```

Memory:
```text
ptr(a,b) # Store address of a to variable b
ref(a,b) # Store value of address b to variable a
set(a,b) # Set value of address b to a (variable or integer literal)
```

Structures:
```text
struct struct_name(struct_attr1[:struct_attr1_type],struct_attr2[:struct_attr2_type],...) # define a struct type. Struct attributes can be numbers or other structs
declare struct_name v # define a struct variable of type struct_name named v 
```

Structures are merely syntactic sugar in BFFuck. For example:
```text
struct pr(fi,se)
pr x
```
creates *variables* `x.fi` and `x.se`. `x` doesn't actually exist.

Libraries:
```text
?libraryname
```
Includes the library `library name` (with file extension).

It first searches the library in current directory, and then in the `stdlib` directory in the package.

There are standard libraries for BFFuck, they are:
* `algo.bff` implements some algorithms. Currently, there are `swap` and `printarray`.
* `alloc.bff` allocates memory.
* `array.bff` manages memory using arrays.
  * `arraystruct.bff` manages arrays packed as structs. 
* `env.bff` gets size of a "byte" specified by the compiler.
* `math.bff` implements some math functions.
* `rng.bff` a not very decent random number generator.

`stdlib.bff` is a shortcut to include all standard libraries.

An example of the `rng.bff` library is here:
```text
?rng.bff
x=0
while(1)
$rnd(x)
outc(x)
endwhile
```
Prints random bytes.

An example of the `algo.bff` library is here:
```text
?algo.bff
?arraystruct.bff
a=11
b=25
$swap(a,b)
out(a)
outc(10)
out(b)
outc(10)
declare array arr
$newarray(arr,3)
$ssseta(arr,1,3)
$printarray(arr,44)
```
Which prints:
```text
25
11
0,3,0
```

#### Flags and shortcuts
You can pass these flags to configure the compilation:
* `byte`: Passed to `BFFuck.compile()`, controls the number of bytes for each number (must be 1, 2 or 4).
* `playfield`: Passed to `BFFuck()`, controls the length of playfield.
* `force_trivial_literals`: Passed to `BFFuck()`. If this is True, literals will always be represented by a bunch of pluses

### Platform
BFFuck is in **pure Python** and therefore it supports any platform.

### Constraints
Programs compiled from BFFuck needs you to have 8 bit cells that wrap.

### Disadvantages
BFFuck currently has these disadvantages:
1. <s>It's numbers are 8 bit numbers.</s> You can choose 8-bit, 16-bit or 32-bit numbers using the `byte` keyword argument. But you need to run it on a 8-bit interpreter. <font color="red">REMEMBER: Using numbers with more bits is slower and increases the size of program largely! If you're using 32 bit, remember to use an extremely optimizing interpreter like bffsree!</font>
2. It has some bugs.


The repository contains some examples, including a Hello World program, a cat program and an A+B program.
