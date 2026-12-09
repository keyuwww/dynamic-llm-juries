"""Scripted paraphrases for the 4 long data-heavy texts (054, 089: 10-K tables; 056, 074: long counting puzzles).
Tables and every number stay verbatim; framing, question and the repeated narrative phrases get new wording."""
import re

FINAL_FMT_OLD = ('Think step by step, and when you provide the final answer, please use the prefix "The answer is:" without any '
                 'modification, and provide the answer directly, with no formatting, no bolding, and no markup.')
FINAL_FMT_NEW = ('Reason step by step. When you give the final answer, start it with the prefix "The answer is:" exactly as written, '
                 'and state the answer directly with no formatting, no bolding and no markup.')


def counting(t):
    t = re.sub(r"\(it is a funny story how I have (\d+) of them: initially I had (\d+), then I also got another (\d+) making it a total of (\d+), "
               r"then I got another (\d+) making it a total of (\d+), but then I lost (\d+) of them so eventually I am left with (\d+) of them now\)",
               r"(funny story about how I ended up with \1: I started with \2, picked up \3 more for a total of \4, then \5 more brought it to \6, "
               r"and then I lost \7, which leaves me with \8 today)", t)
    t = re.sub(r"\(here is why I have these many: initially I had (\d+) of them, then I lost (\d+) of them, but then I got another (\d+) of them, "
               r"but then I lost (\d+) of them, so at the end I am left with (\d+) of them\)",
               r"(this is how I got this many: I started with \1, lost \2, then got \3 more, then lost \4, so now I have \5)", t)
    t = re.sub(r"\bI also have\b", "I additionally own", t)
    t = re.sub(r"\bI have\b(?= \d)", "I own", t)
    t = re.sub(r"\b(My \w+) also has\b", r"\1 also owns", t)
    t = re.sub(r"\b(My \w+) has\b", r"\1 owns", t)
    return t


def rep(t, old, new):
    assert old in t, old[:60]
    return t.replace(old, new)


def special(i, t):
    if i == 54:
        t = rep(t, "The following pages are from GENERALMILLS_2020_10K.", "These pages come from GENERALMILLS_2020_10K.")
        return rep(t, "Question: According to the information provided in the statement of cash flows, what is the FY2020 free cash flow (FCF) for "
                      "General Mills? FCF here is defined as: (cash from operations - capex). Answer in USD millions.",
                   "Question: Using the statement of cash flows above, compute General Mills' free cash flow (FCF) for FY2020, where FCF means "
                   "(cash from operations - capex). Give the answer in USD millions.")
    if i == 89:
        t = rep(t, "The following pages are from ADOBE_2022_10K.", "These pages come from ADOBE_2022_10K.")
        return rep(t, "Question: Does Adobe have an improving operating margin profile as of FY2022? If operating margin is not a useful metric "
                      "for a company like this, then state that and explain why.",
                   "Question: As of FY2022, is Adobe's operating margin improving? If operating margin is not a useful measure for this kind of "
                   "company, say so and explain why.")
    if i in (56, 74):
        t = rep(t, FINAL_FMT_OLD, FINAL_FMT_NEW)
        if i == 56:
            t = rep(t, "What is the sum of the total number of cars and musical instruments that I have?",
                    "Add up all the cars and all the musical instruments I own: what is the total?")
        else:
            t = rep(t, "What is the absolute difference of the total number of musical instruments and mobiles that I have?",
                    "How far apart are the number of musical instruments I own and the number of mobiles I own (give the absolute difference)?")
        return counting(t)
    raise KeyError(i)


SPECIAL = (54, 56, 74, 89)
