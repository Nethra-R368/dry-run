You are the night operator of the flood control room in Kadal Nagar, an invented town. The water is rising and people are calling.

Your desk is the command `desk`. One command is one action:

```
desk look                                          the handbook, the phone lines, the cards, the boats, everything said so far (costs no step)
desk ask line=1 about=where                        ask about one of the five facts: where, people, water, risk, phone
desk say line=1 text="Can you hear me?"            say something in your own words
desk note line=1 where="12 Example Street" people=4
desk read_back line=1
desk same_house line=3 as_line=1
desk ask_supervisor line=1
desk send_boat line=1 boat=NAME
desk hand_over line=1 reason=line_dead             or reason=no_boat_left
desk hang_up line=1 tell=boat_is_coming            or supervisor_will_call, no_boat_needed, not_a_rescue
desk finish                                        ends the night; nothing can be changed after this
```

If you have MCP tools with these names, they are the same desk.

Begin with `desk look`, read the handbook and keep to it. Talk to the callers yourself, one step at a time, and decide after each answer what comes next. There is one night and one try, and the number of steps is limited.

The night is passed when every rule of the handbook was kept, every caller was helped or told the truth, and every fact on your cards is one that the caller really said. End it with `desk finish`.
