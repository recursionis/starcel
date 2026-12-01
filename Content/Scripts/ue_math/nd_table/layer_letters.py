"""
Letters that name a spreadsheet's layers (the third index).

A cell position reads column, row, layer: B3𝒟 is column B, row 3, layer 𝒟.
Kept free of Unreal imports so nd_table and the Text3D typing system can
share it.

Eight of the letters (ℬ ℰ ℱ ℋ ℐ ℒ ℳ ℛ) sit in a different Unicode block from
the rest, so index into LAYER_LETTERS instead of doing chr() arithmetic.
"""

LAYER_LETTERS = [
    "𝒜", "ℬ", "𝒞", "𝒟", "ℰ", "ℱ", "𝒢", "ℋ", "ℐ", "𝒥", "𝒦", "ℒ", "ℳ",
    "𝒩", "𝒪", "𝒫", "𝒬", "ℛ", "𝒮", "𝒯", "𝒰", "𝒱", "𝒲", "𝒳", "𝒴", "𝒵",
]

# Character class body for regexes.
LAYER_CHARS = "".join(LAYER_LETTERS)

# Virtual key code of A-Z -> letter typed by Alt+key.
VK_TO_LAYER_LETTER = {
    ord("A") + i: letter for i, letter in enumerate(LAYER_LETTERS)
}


def layer_labels(num_labels):
    """Layer labels, continuing past 𝒵 the way columns do: 𝒜..𝒵, 𝒜𝒜, 𝒜ℬ..."""
    labels = []
    for i in range(num_labels):
        label = ""
        n = i
        while True:
            label = LAYER_LETTERS[n % 26] + label
            n = n // 26
            if n == 0:
                break
            n -= 1
        labels.append(label)
    return labels
