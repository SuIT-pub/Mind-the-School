init -2 python:
    default_fallback = Event(EVENT_ALWAYS, "default_fallback_event")

init -3 python:
    import re
    import random
    import keyword
    import time
    from typing import Any, Dict, List, Optional, Tuple, Union
    from deprecated import deprecated
    
    seenEvents = {}
    highlight_register = {}

    ###########################
    # region Register Methods #

    def register_highlighting(*storages: EventStorage):
        for storage in storages:
            if storage.get_location() == "fragment":
                continue
            if storage.get_location() not in highlight_register.keys():
                highlight_register[storage.get_location()] = {}
            highlight_register[storage.get_location()][storage.get_name()] = storage

    def is_highlight_for_location_available(location: str) -> bool:
        if location not in highlight_register.keys():
            return False
        return any(storage.has_available_highlight_events() for storage in highlight_register[location].values())

    def is_event_for_location_available(location: str) -> bool:
        if location not in highlight_register.keys():
            return False
        return any(storage.has_available_events() for storage in highlight_register[location].values())

    def update_available_highlights():
        for location in highlight_register.keys():
            overview_highlight_available[location] = is_highlight_for_location_available(location)

    def update_available_events():
        for location in highlight_register.keys():
            overview_events_available[location] = is_event_for_location_available(location)

    def get_available_highlight(location: str) -> bool:
        if location not in overview_highlight_available.keys():
            return False
        return overview_highlight_available[location]

    def get_available_event(location: str) -> bool:
        if location not in overview_events_available.keys():
            return False
        return overview_events_available[location]

    # endregion
    ###########################

    ######################
    # region Seen Events #

    def restore_seen_events():
        """
        Point seenEvents at the save's seen_events after a load.

        seenEvents is created at init, so a load resets it to {} while the counts live
        on in game data; until the next set_event_seen merged them back, every
        EventSeenCondition checked right after loading saw nothing as seen.
        """
        global seenEvents
        saved = get_game_data("seen_events")
        if not saved:
            return
        # very old saves stored booleans
        seenEvents = {event: int(seen) for event, seen in saved.items()}
        set_game_data("seen_events", seenEvents)

    def register_seen_event(event: str):
        global seenEvents
        if seenEvents == None:
            seenEvents = {}
        if event not in seenEvents.keys():
            seenEvents[event] = 0

    def set_event_seen(event_name: str):
        if not is_event_registered(event_name):
            return

        global seenEvents

        seen_events = get_game_data("seen_events")
        if seen_events == None:
            seen_events = {}
        for event, seen in seen_events.items():
            if seen == True:
                seenEvents[event] = 1
                seen_events[event] = 1
            elif seen == False:
                seenEvents[event] = 0
                seen_events[event] = 0

            if event not in seenEvents.keys():
                seenEvents[event] = seen
            elif seen > seenEvents[event]:
                seenEvents[event] = seen

        if event_name not in seenEvents.keys():
            seenEvents[event_name] = 0
        seenEvents[event_name] = seenEvents[event_name] + 1
        set_game_data("seen_events", seenEvents)

        if all(get_event_seen(event) for event in seenEvents.keys()):
            set_game_data("all_events_seen", True)

    def get_event_seen(event_name: str) -> bool:
        if not is_event_registered(event_name):
            return False

        global seenEvents

        if event_name not in seenEvents.keys():
            return False
        return seenEvents[event_name] > 0

    def get_event_seen_count(event_name: str) -> int:
        if not is_event_registered(event_name):
            return 0

        global seenEvents

        if event_name not in seenEvents.keys():
            return 0
        return seenEvents[event_name]

    def get_events_seen(list_of_events: [str]) -> bool:
        """
        A sligthly more performant implementation of get_event_seen for checking multiple events at once

        ### Parameters:
        1. list_of_events: [str]
            - List to check
        ### Return:
        1. bool
            - Returns true only if all events have been seen
            - Ignores duplicates
        """

        global seenEvents
        onlyAlreadySeen = [key for key, value in seenEvents.items() if value]

        return set(list_of_events).issubset(set(onlyAlreadySeen))
        
    # endregion
    ######################

    ########################
    # region Event classes #
    ########################

    class EventStorage:
        """
        EventStorage is a class that stores events and can call them when needed.

        ### Attributes:
        1. name: str
            - The name of the EventStorage. This is used to identify the EventStorage.
        2. fallback: :class:`Event`
            - The fallback event that is called when no other events are available.
        3. events: Dict[int, Dict[str, :class:`Event`]]
            - The events that are stored in the EventStorage. The events are stored in a dictionary with the select type as the key and the dictionary as a value.
            - The event Dictionary is a dictionary with the event id as the key and the event as the value.
            - Select type 1 represents an event that is called first and blocks all other events.
            - Select type 2 represents an Event that is called together with all other events of select type 2 and then moves on to select type 3.
            - Select type 3 represents a set of events from which one is called randomly.
        4. fallback_text: str
            - The text that is displayed when the fallback event is called.

        ### Methods:
        1. :func:`get_name`() -> str
            - Returns the name of the EventStorage.
        2. :func:`get_type() -> str`
            - Returns the type of the EventStorage.
        3. :func:`add_event(event: :class:`Event`)`
            - Adds an event to the EventStorage.
        4. :func:`remove_event(event_id: str)`
            - Removes an event from the EventStorage.
        5. :func:`count_available_events(select_type: int = 0, **kwargs) -> int`
            - Counts the number of events that are available.
            - If select_type is 0, all events are counted.
            - Otherwise only the events with the given select type are counted.
        6. :func:`count_available_events_with_fallback(select_type: int = 0, **kwargs) -> int`
            - Counts the number of events that are available.
            - If select_type is 0, all events are counted.
            - Otherwise only the events with the given select type are counted.
            - If no events are available, 1 is returned.
        7. :func:`get_available_events(select_type: int = 0, **kwargs) -> List[:class:`Event`]`
            - Returns a list of all available events.
            - If select_type is 0, all events are returned.
            - Otherwise only the events with the given select type are returned.
        8. :func:`get_available_events_with_fallback(select_type: int = 0, **kwargs) -> List[:class:`Event`]`
            - Returns a list of all available events.
            - If select_type is 0, all events are returned.
            - Otherwise only the events with the given select type are returned.
            - If no events are available, the fallback event is returned.
        9. :func:`call_available_event(select_type: int = 0, **kwargs)`
            - Calls all available events depending on the select type.
            - If select_type is 0, all events are called.
            - Otherwise only the events with the given select type are called.
        10. :func:`check_all_events()`
            - Checks if all events are created correctly.
        """

        def __init__(self, name: str, location: str, *options: Option, fallback: Event = None, fallback_text: str = "There is nothing to do here."):
            self.name = name
            self.fallback = fallback if fallback != None else default_fallback
            self.fallback_text = fallback_text
            self.events = {
                1: {},
                2: {},
                3: {},
            }
            self.location = location
            
            self.options = OptionSet(*options)

            # load-time storages only: replacements happen at load time, and a
            # storage built at runtime mustn't grow the list
            if renpy.is_init_phase():
                event_storage_register.append(self)
            
            self.debuff_list = []
            self.debuff_value = 0.0
            if self.options.has_option("EventSeenDebuff"):
                self.debuff_value = self.options.get_option("EventSeenDebuff").debuff

        def _update(self):
            """
            Updates the title of the :class:`EventStorage`.
            """

            if not hasattr(self, 'fallback_text'):
                self.fallback_text = "There is nothing to do here."

            if not hasattr(self, 'options'):
                self.options = {}

        def check_all_events(self):
            """
            Checks if all events are created correctly.
            If any event is not properly set up, an error message is printed.
            """

            for event in self.events[1].values():
                event.check_event()
            for event in self.events[2].values():
                event.check_event()
            for event in self.events[3].values():
                event.check_event()

        def register_event_for_location(self, event: Event, location: str):
            """
            Registers an event for a location.
            This is used to make sure that the event is only called when the player is at the location.

            ### Parameters:
            1. event: :class:`Event`
                - The event that is registered.
            2. location: str
                - The location that the event is registered for.
            """

            if event.override_location != None:
                location = event.override_location

            event.set_location(location)

            if location not in location_event_register.keys():
                location_event_register[location] = set()

            location_event_register[location].add(event)

        def check_all_options(self, **kwargs):
            return self.options.check_options(**kwargs)
        
        def check_for_option(self, name: str, **kwargs):
            return self.options.has_option(name) and self.options.get_option(name).check_option(**kwargs)

        ###################
        # Attribute getters

        def get_fallback(self) -> Event:
            """
            Returns the fallback event of the :class:`EventStorage`.

            ### Returns:
            1. Event
                - The fallback event of the :class:`EventStorage`.
            """

            return self.fallback

        def get_name(self) -> str:
            """
            Returns the name of the :class:`EventStorage`.

            ### Returns:
            1. str
                - The name of the :class:`EventStorage`.
            """

            return self.name

        def get_location(self) -> str:
            """
            Returns the location of the :class:`EventStorage`.

            ### Returns:
            1. str
                - The location of the :class:`EventStorage`.
            """

            return self.location

        def get_type(self) -> str:
            """
            Returns the type of the :class:`EventStorage`.

            ### Returns:
            1. str
                - The type of the :class:`EventStorage`.
                - In this case ":class:`EventStorage`"
            """

            return "EventStorage"

        ###################

        ###############
        # Event Handler

        def add_event(self, *events: Event):
            """
            Adds an event to the :class:`EventStorage`.
            The event gets sorted automatically under its select type.

            ### Parameters:
            1. *events: :class:`Event`
                - The events that are added to the :class:`EventStorage`.
            """

            self._record_mod_pool_change()

            if not is_mod_active(active_mod_key):
                return

            for event in events:
                register_seen_event(event.get_event())

                if event.get_id() not in self.events[event.get_select_type()].keys():
                    self.register_event_for_location(event, self.location)    
                    register_event_replay_category(event)
                    self.events[event.get_select_type()][event.get_id()] = event

        def overwrite_event(self, *events: Event):
            """
            Adds an event to the :class:`EventStorage`.
            Overwrites the event if it already exists.
            The event gets sorted automatically under its select type.

            ### Parameters:
            1. *events: :class:`Event`
                - The events that are added to the EventStorage.
            """

            self._record_mod_pool_change()

            if not is_mod_active(active_mod_key):
                return

            for event in events:
                register_seen_event(event.get_event())

                self.register_event_for_location(event, self.location)
                self.events[event.get_select_type()][event.get_id()] = event

        def _record_mod_pool_change(self):
            # an action another mod (or the base game) set up, getting events from this one
            owner = getattr(self, "mod_key", None)
            if owner is not None and owner != active_mod_key:
                record_mod_change("pool_event", "{} / {}".format(self.location, self.name))

        def remove_event(self, event_id: str):
            """
            Removes an event from the :class:`EventStorage`.
            """

            # an event sits under one select type only; a plain del on all three
            # raised a KeyError for the other two
            for events in self.events.values():
                events.pop(event_id, None)

        ###############

        ##############
        # Event getter

        def get_events(self, select_type: int = 0) -> List[Event]:
            """
            Returns a list of all events.
            If select_type is 0, all events are returned.
            Otherwise only the events with the given select type are returned.

            ### Parameters:
            1. select_type: int (Default 0)
                - The select type of the events that are returned.
                - If select_type is 0, all events are returned.

            ### Returns:
            1. List[:class:`Event`]
                - A list of all events.
                - If select_type is 1 all events of select type 1 are returned.
                - If select_type is 2 all events of select type 2 are returned.
                - If select_type is 3 all events of select type 3 are returned.
            """

            if select_type == 1:
                return list(self.events[1].values())
            if select_type == 2:
                return list(self.events[2].values())
            if select_type == 3:
                return list(self.events[3].values())
            return list(self.events[1].values()) + list(self.events[2].values()) + list(self.events[3].values())

        def get_event_count(self, select_type: int = 0) -> int:
            if select_type == 1:
                return len(self.events[1])
            if select_type == 2:
                return len(self.events[2])
            if select_type == 3:
                return len(self.events[3])
            return len(self.events[1]) + len(self.events[2]) + len(self.events[3])

        def get_event_by_index(self, index: int, select_type: int = 0) -> Event:
            """
            Returns an event by its index.
            If select_type is 0, all events are considered.
            Otherwise only the events with the given select type are considered.

            ### Parameters:
            1. index: int
                - The index of the event.
            2. select_type: int (Default 0)
                - The select type of the events that are considered.
                - If select_type is 0, all events are considered.

            ### Returns:
            1. :class:`Event`
                - The event with the given index.
            """

            event_list = self.get_events(select_type)

            if index < 0 or index >= len(event_list):
                return None
            else:
                return event_list[index]

        def has_available_highlight_events(self, **kwargs) -> bool:
            """
            Returns True if there are any events of select type 1 or 2 that are available.

            ### Returns:
            1. bool
                - True if there are any events of select type 1 or 2 that are available.
                - False if there are no events of select type 1 or 2 that are available.
            """

            return any(event.is_highlighted(**kwargs) for events_by_id in self.events.values() for event in events_by_id.values())

        def has_available_high_prio_events(self, **kwargs) -> bool:
            """
            Returns True if there are any events of select type 1 or 2 that are available.

            ### Returns:
            1. bool
                - True if there are any events of select type 1 or 2 that are available.
                - False if there are no events of select type 1 or 2 that are available.
            """

            for event in self.events[1].values():
                if event.is_available(**kwargs):
                    return True
            for event in self.events[2].values():
                if event.is_available(**kwargs):
                    return True
            return False

        def has_available_events(self, select_type: int = 0, **kwargs) -> bool:
            return self.count_available_events(select_type, **kwargs) > 0

        def count_available_events(self, select_type: int = 0, **kwargs) -> int:
            """
            Counts the number of events that are available.
            If select_type is 0, all events are counted.

            ### Parameters:
            1. select_type: int (Default 0)
                - The select type of the events that are counted.
                - If select_type is 0, all events are counted.

            ### Returns:
            1. int
                - The number of events that are available.
                - If select_type is 1 a maximum of 1 is returned.
                - If select_type is 2 or 3 all available events of that select type are counted.
            """

            return self.count_available_events_and_prio(select_type, **kwargs)[0]

        def count_available_events_and_prio(self, select_type: int = 0, **kwargs) -> Tuple[int, bool]:
            """
            Counts the number of events that are available.
            If select_type is 0, all events are counted.

            ### Parameters:
            1. select_type: int (Default 0)
                - The select type of the events that are counted.
                - If select_type is 0, all events are counted.

            ### Returns:
            1. int
                - The number of events that are available.
                - If select_type is 1 a maximum of 1 is returned.
                - If select_type is 2 or 3 all available events of that select type are counted.
            """

            if "event_type" not in kwargs.keys():
                kwargs["event_type"] = self.name

            if select_type == 0 or select_type == 1:
                for event in self.events[1].values():
                    if event.is_available(**kwargs):
                        return 1, True
            if select_type == 0 or select_type == 2:
                output = 0
                for event in self.events[2].values():
                    if event.is_available(**kwargs):
                        output += 1
                if output != 0:
                    return output, True
            if select_type == 0 or select_type == 3:
                output = 0
                for event in self.events[3].values():
                    if event.is_available(**kwargs):
                        output += 1
                return output, False
            return 0, False

        def count_available_events_and_highlight(self, select_type: int = 0, **kwargs) -> Tuple[int, bool]:
            """
            Counts the number of events that are available.
            If select_type is 0, all events are counted.

            ### Parameters:
            1. select_type: int (Default 0)
                - The select type of the events that are counted.
                - If select_type is 0, all events are counted.

            ### Returns:
            1. int
                - The number of events that are available.
                - If select_type is 1 a maximum of 1 is returned.
                - If select_type is 2 or 3 all available events of that select type are counted.
            """

            if "event_type" not in kwargs.keys():
                kwargs["event_type"] = self.name

            if select_type == 0 or select_type == 1:
                for event in self.events[1].values():
                    if event.is_available(**kwargs) and event.check_options(Highlight = True, **kwargs):
                        return 1, True
            if select_type == 0 or select_type == 2:
                output = 0
                for event in self.events[2].values():
                    if event.is_available(**kwargs) and event.check_options(Highlight = True, **kwargs):
                        output += 1
                if output != 0:
                    return output, True
            if select_type == 0 or select_type == 3:
                output = 0
                with_highlight = False
                for event in self.events[3].values():
                    if event.is_available(**kwargs) and event.check_options(Highlight = True, **kwargs):
                        output += 1
                        # only an event that can actually run may light up the action
                        if event.force_highlight:
                            with_highlight = True
                        # the building already lights up for a highlighted event inside a selector,
                        # so the action that opens the selector has to as well
                        if isinstance(event, EventSelect) and event.is_highlighted():
                            with_highlight = True
                return output, with_highlight
            return 0, False

        def count_available_events_with_fallback(self, select_type: int = 0, **kwargs) -> int:
            """
            Counts the number of events that are available.
            This method is the same as :func:`count_available_events` except that if no events are available, 1 is returned representing the fallback event.

            ### Parameters:
            1. select_type: int (Default 0)
                - The select type of the events that are counted.
                - If select_type is 0, all events are counted.

            ### Returns:
            1. int
                - The number of events that are available.
                - If select_type is 1 a maximum of 1 is returned.
                - If select_type is 2 or 3 all available events of that select type are counted.
                - If no events are available, 1 is returned.
            """

            return self.count_available_events_with_fallback_and_prio(select_type, **kwargs)[0]

        def count_available_events_with_fallback_and_prio(self, select_type: int = 0, **kwargs) -> Tuple[int, bool]:
            """
            Counts the number of events that are available.
            This method is the same as :func:`count_available_events` except that if no events are available, 1 is returned representing the fallback event.

            ### Parameters:
            1. select_type: int (Default 0)
                - The select type of the events that are counted.
                - If select_type is 0, all events are counted.

            ### Returns:
            1. int
                - The number of events that are available.
                - If select_type is 1 a maximum of 1 is returned.
                - If select_type is 2 or 3 all available events of that select type are counted.
                - If no events are available, 1 is returned.
            """

            output, prio = self.count_available_events_and_prio(select_type, **kwargs)

            if output == 0:
                return 1, False
            return output, prio

        def count_available_events_with_fallback_and_highlight(self, select_type: int = 0, **kwargs) -> Tuple[int, bool]:
            """
            Counts the number of events that are available.
            This method is the same as :func:`count_available_events` except that if no events are available, 1 is returned representing the fallback event.

            ### Parameters:
            1. select_type: int (Default 0)
                - The select type of the events that are counted.
                - If select_type is 0, all events are counted.

            ### Returns:
            1. int
                - The number of events that are available.
                - If select_type is 1 a maximum of 1 is returned.
                - If select_type is 2 or 3 all available events of that select type are counted.
                - If no events are available, 1 is returned.
            """

            output, prio = self.count_available_events_and_highlight(select_type, **kwargs)

            if output == 0:
                return 1, False
            return output, prio

        def get_available_events(self, select_type: int = 0, debuff = False, exclude = (), **kwargs) -> List[Event]:
            """
            Returns a list of all available events.
            If select_type is 0, all available events are returned.
            Otherwise only the events with the given select type are returned.

            ### Parameters:
            1. select_type: int (Default 0)
                - The select type of the events that are returned.
                - If select_type is 0, all events are returned.
            2. debuff: bool (Default False)
                - Weighs the select type 3 pick by how often each event was seen.
            3. exclude: Iterable[str] (Default ())
                - Event ids to leave out, e.g. events the player just declined
                    in the kink prompt, so the storage picks another one.

            ### Returns:
            1. List[:class:`Event`]
                - A list of all available events.
                - If select_type is 1 the first available event is returned.
                - If select_type is 2 a list of all available events of select type 2 are returned
                - If select_type is 3 a random event from all available select type 3 events is returned
            """

            if "event_type" not in kwargs.keys():
                kwargs["event_type"] = self.name

            def candidates(select_type: int) -> List[Event]:
                return [event for event in self.events[select_type].values() if event.get_id() not in exclude]

            if select_type == 0 or select_type == 1:
                events = get_highest_priority_available_events(*candidates(1), **kwargs)
                if len(events) != 0:
                    return [events[0]]

            if select_type == 0 or select_type == 2:
                output = get_highest_priority_available_events(*candidates(2), **kwargs)
                if len(output) != 0:
                    return output

            if select_type == 0 or select_type == 3:
                output = get_highest_priority_available_events(*candidates(3), **kwargs)
                if len(output) != 0:
                    if debuff:
                        self.check_debuff_reset()
                        output = self.apply_debuff(*output)
                        self.debuff_list.append(output.get_id())
                        return [output]
                    return [random.choice(output)]

            return []

        def check_debuff_reset(self):
            debuff_length = len(self.debuff_list)
            if debuff_length >= 10 or debuff_length >= self.get_event_count(3):
                self.debuff_list = []

        def apply_debuff(self, *events: Event) -> Optional[Event]:
            """
            Picks one event with weights derived from how often each id appears on ``debuff_list``.

            Each occurrence on ``debuff_list`` multiplies that event's relative weight by
            ``(1 - debuff_value)`` (e.g. debuff_value 0.25 → 25% less mass per stack vs an unseen event).
            Weights are normalized before calling ``get_random_choice``.

            ### Parameters:
            1. *events: :class:`Event`
                - Candidate events (typically all available select type 3 events).

            ### Returns:
            1. Optional[:class:`Event`]
                - The chosen event, or None if ``events`` is empty.
            """
            event_list = list(events)
            if len(event_list) == 0:
                return None

            if (
                not self.debuff_list
                or self.debuff_value is None
                or self.debuff_value <= 0
            ):
                return random.choice(event_list)

            log_separator()
            log_val("event_list", event_list)
            log_val("debuff_list", self.debuff_list)

            rel_weights = []
            for event in event_list:
                debuff_value = self.debuff_value if event.debuff_value == -1.0 else event.debuff_value
                factor = max(0.0, min(1.0, 1.0 - float(debuff_value)))
                debuff_count = self.debuff_list.count(event.get_id())
                rel_weights.append(factor**debuff_count)

            log_val("rel_weights", rel_weights)

            total_w = sum(rel_weights)
            if total_w <= 0:
                return random.choice(event_list)

            selection_list = [(w / total_w, ev) for w, ev in zip(rel_weights, event_list)]
            return get_random_choice(*selection_list)

        def get_available_events_with_fallback(self, select_type: int = 0, debuff = False, **kwargs) -> List[Event]:
            """
            Returns a list of all available events.
            This method is the same as :func:`get_available_events` except that if no events are available, the fallback event is returned.

            ### Parameters:
            1. select_type: int (Default 0)
                - The select type of the events that are returned.
                - If select_type is 0, all events are returned.

            ### Returns:
            1. List[:class:`Event`]
                - A list of all available events.
                - If select_type is 1 the first available event is returned.
                - If select_type is 2 a list of all available events of select type 2 are returned
                - If select_type is 3 a random event from all available select type 3 events is returned
                - If no events are available, the fallback event is returned.
            """

            output = self.get_available_events(select_type, debuff, **kwargs)

            if len(output) == 0:
                return [self.fallback]
            return output

        def get_one_possible_event(self, select_type: int = 0, debuff = False, **kwargs) -> Event:
            """
            Returns a random event from the available events.
            If no events are available, the fallback event is returned.

            ### Parameters:
            1. select_type: int (Default 0)
                - The select type of the events that are returned.
                - If select_type is 0, all events are returned.

            ### Returns:
            1. :class:`Event`
                - A random event from the available events.
                - If no events are available, the fallback event is returned.
            """

            repeatable = get_kwargs("repeatable", False, **kwargs)
            used_events = get_kwargs("used_events_repeatable", [], **kwargs)

            events = self.get_available_events(select_type, debuff, **kwargs)
            if not repeatable:
                events = [event for event in events if event not in used_events]
            if len(events) == 0:
                return None
            return random.choice(events)

        def get_one_possible_event_with_fallback(self, select_type: int = 0, debuff = False, **kwargs) -> Event:
            """
            Returns a random event from the available events.
            If no events are available, the fallback event is returned.

            ### Parameters:
            1. select_type: int (Default 0)
                - The select type of the events that are returned.
                - If select_type is 0, all events are returned.

            ### Returns:
            1. :class:`Event`
                - A random event from the available events.
                - If no events are available, the fallback event is returned.
            """

            events = self.get_available_events_with_fallback(select_type, debuff, **kwargs)
            if len(events) == 0 and self.fallback == None:
                return None
            elif len(events) == 0:
                return self.fallback
            return random.choice(events)

        ##############

        ##############

    class FragmentStorage(EventStorage):
        def __init__(self, name: str, *options: Option):
            super().__init__(name, "fragment", *options, None, "")

            # FragmentRepeatOption handling
            self.repeat_amount = 1
            self.repeat_repeatable = False # determines if a fragment can occur multiple times during repeating
            for option in options:
                if isinstance(option, FragmentRepeatOption):
                    option_data = option.get_values()
                    self.repeat_amount = get_kwargs("number", 1, **option_data)
                    self.repeat_repeatable = get_kwargs("repeatable", False, **option_data)
                    break

            self.register_storage_as_fragment()
        
        def add_event(self, *events: EventFragment):
            """
            Adds an event to the :class:`EventStorage`.
            The event gets sorted automatically into the correct priority.

            ### Parameters:
            1. *events: :class:`Event`
                - The events that are added to the EventStorage.
            """

            for event in events:
                register_seen_event(event.get_event())

                if event.get_id() not in self.events[event.get_select_type()].keys():
                    self.register_event_for_location(event, 'fragment')
                    self.events[event.get_select_type()][event.get_id()] = event
        
        def register_storage_as_fragment(self):
            """
            Registers the :class:`EventStorage` as a fragment.
            This is used to make sure that the :class:`EventStorage` is not saved in the save file.
            """

            if self.get_name() not in fragment_storage_register.keys():
                fragment_storage_register[self.get_name()] = self

    @deprecated(version='0.2.2', reason="Highly unstable — do not use.")
    class TempEventStorage(EventStorage):
        """
        Subclass of :class:`EventStorage`.

        DEPRECATED — highly unstable, do not use.

        TempEventStorage is a class that stores events and can call them when needed.
        The difference to :class:`EventStorage` is that TempEventStorage does not store the events permanently.
        Instead the events are removed from the TempEventStorage after they are called.

        ### Attributes:
        1. name: str
            - The name of the EventStorage. This is used to identify the EventStorage.
        2. fallback: Event
            - The fallback event that is called when no other events are available.
        3. events: List[:class:`Event`]
            - The events that are stored in the EventStorage. The events are stored in a list.
        """

        def __init__(self, name: str, location: str, *options: Option, fallback: Event = None, fallback_text: str = "How did you end up here? That shouldn't have happened. Better notify the dev about this."):
            super().__init__(name, location, *options, fallback = fallback, fallback_text = fallback_text)
            self.events = []

        def _update(self):
            pass

        def check_all_events(self):
            """
            Checks if all events are created correctly.
            If any event is not properly set up, an error message is printed.
            """

            for event in self.events:
                event.check_event()

        ##################
        # Attribute getter

        def get_type(self) -> str:
            """
            Returns the type of the :class:`EventStorage`.

            ### Returns:
            1. str
                - The type of the :class:`EventStorage`.
                - In this case ":class:`TempEventStorage`"
            """

            return "TempEventStorage"

        ###############
        # Event handler

        def add_event(self, *event: Event):
            """
            Adds an event to the :class:`EventStorage`.

            ### Parameters:
            1. *event: :class:`Event`
                - The events that are added to the :class:`EventStorage`.
            """

            if self.location != "":
                for event_obj in event:
                    self.register_event_for_location(event_obj, self.location)

            self.events.extend(event)

        def force_add_event(self, *event: Event):
            """
            Force-adds an event to the :class:`EventStorage`.

            ### Parameters:
            1. *event: :class:`Event`
                - The events that are added to the :class:`EventStorage`.
            """

            if self.location != "":
                for event_obj in event:
                    self.register_event_for_location(event_obj, self.location)

            if not contains_game_data("temp_event_blocker"):
                set_game_data("temp_event_blocker", [])

            for event_obj in event:
                get_game_data("temp_event_blocker").remove(event_obj.get_id())
                self.events.append(event_obj)

        def remove_event(self, event_obj: str | Event):
            """
            Removes an event from the :class:`EventStorage`.

            ### Parameters:
            1. event_obj: str | :class:`Event`
                - The event that is removed from the :class:`EventStorage`.
            """

            new_events = []

            if isinstance(event_obj, Event):
                event_obj = event_obj.get_id()
            self.events = list(filter(lambda event: event.get_id() != event_obj, self.events))

        ##############
        # Event getter

        def has_available_highlight_events(self, **kwargs) -> bool:
            """
            Returns True if there are any events with priority 1 or 2 that are available.

            ### Returns:
            1. bool
                - True if there are any events with priority 1 or 2 that are available.
                - False if there are no events with priority 1 or 2 that are available.
            """

            for event in self.events:
                if event.is_available(**kwargs) and event.check_options(Highlight = True, **kwargs):
                    return True
            return False

        def has_available_high_prio_events(self, **kwargs) -> bool:
            """
            Returns True if there are any events with priority 1 or 2 that are available.

            ### Returns:
            1. bool
                - True if there are any events with priority 1 or 2 that are available.
                - False if there are no events with priority 1 or 2 that are available.
            """

            for event in self.events:
                if event.is_available(**kwargs):
                    return True
            return False

        def has_available_events(self, _priority = 0, **kwargs) -> bool:
            return self.count_available_events(_priority, **kwargs) > 0

        def count_available_events(self, _priority = 0, **kwargs) -> int:
            """
            Counts the number of events that are available.

            ### Parameters:
            1. _priority: int (Default 0)
                - This parameter is not used

            ### Returns:
            1. int
                - The number of events that are available.
            """

            return self.count_available_events_and_prio(**kwargs)[0]

        def count_available_events_and_prio(self, _priority = 0, **kwargs) -> Tuple[int, bool]:
            """
            Counts the number of events that are available.

            ### Parameters:
            1. _priority: int (Default 0)
                - This parameter is not used

            ### Returns:
            1. int
                - The number of events that are available.
            """

            output = 0

            if "event_type" not in kwargs.keys():
                kwargs["event_type"] = self.name + "_timed"

            for event in self.events:
                if (event.is_available(**kwargs)):
                    output += 1

            return output, output != 0

        def count_available_events_and_highlight(self, _priority = 0, **kwargs) -> Tuple[int, bool]:
            """
            Counts the number of events that are available.

            ### Parameters:
            1. _priority: int (Default 0)
                - This parameter is not used

            ### Returns:
            1. int
                - The number of events that are available.
            """

            output = 0

            if "event_type" not in kwargs.keys():
                kwargs["event_type"] = self.name + "_timed"

            for event in self.events:
                if event.is_available(**kwargs) and event.check_options(Highlight = True, **kwargs):
                    output += 1

            return output, output != 0
        

        def count_available_events_with_fallback(self, _priority = 0, **kwargs) -> int:
            """
            Counts the number of events that are available.
            This method is the same as :func:`count_available_events` except that if no events are available, 1 is returned representing the fallback event.

            ### Parameters:
            1. _priority: int (Default 0)
                - This parameter is not used

            ### Returns:
            1. int
                - The number of events that are available.
                - If no events are available, 1 is returned.
            """

            return self.count_available_events_with_fallback_and_prio(**kwargs)[0]

        def count_available_events_with_fallback_and_prio(self, _priority = 0, **kwargs) -> Tuple[int, bool]:
            """
            Counts the number of events that are available.
            This method is the same as :func:`count_available_events` except that if no events are available, 1 is returned representing the fallback event.

            ### Parameters:
            1. _priority: int (Default 0)
                - This parameter is not used

            ### Returns:
            1. int
                - The number of events that are available.
                - If no events are available, 1 is returned.
            """

            output = 0

            if "event_type" not in kwargs.keys():
                kwargs["event_type"] = self.name + "_timed"

            for event in self.events:
                if (event.is_available(**kwargs)):
                    output += 1

            if output == 0:
                return 1, False
            return output, True

        def count_available_events_with_fallback_and_highlight(self, _priority = 0, **kwargs) -> Tuple[int, bool]:
            """
            Counts the number of events that are available.
            This method is the same as :func:`count_available_events` except that if no events are available, 1 is returned representing the fallback event.

            ### Parameters:
            1. _priority: int (Default 0)
                - This parameter is not used

            ### Returns:
            1. int
                - The number of events that are available.
                - If no events are available, 1 is returned.
            """

            output = 0

            if "event_type" not in kwargs.keys():
                kwargs["event_type"] = self.name + "_timed"

            for event in self.events:
                if event.is_available(**kwargs) and event.check_options(Highlight = True, **kwargs):
                    output += 1

            if output == 0:
                return 1, False
            return output, True

    class Event:
        """
        This class represents an event that can be called.

        ### Parameters:
        1. select_type: int
            - EVENT_BLOCKING, EVENT_ALWAYS or EVENT_RANDOM.
            - 1 = highest (the first 1 to occur is called blocking all other events)
            - 2 = middle (all 2's are called after each other)
            - 3 = lowest (selected random among 3's)
        2. event: str
            - The name of the event. This is used to call the event.
        3. *conditions: :class:`Condition` | :class:`Selector` | :class:`Option` | :class:`Pattern`
            - A list of conditions, selectors or options or patterns
            - The conditions need to be fulfilled for the event to be available.
            - The selectors are used to store values that can be used in the event.
            - The options are used to apply options to the event
            - The patterns are used to apply patterns to the event
        4. thumbnail: str (Default "")
            - The thumbnail of the event.
        5. register_self: bool (Default True)
            - If True, the event is registered in the event_register.
        6. override_location: str (Default None)
            - If set, the location of the event is set to this value.
        7. title: str (Default None)
            - The name shown for the event in menus and the journal.
            - A names-file entry with the event id still wins, so mods can rename it.

        ### Attributes:
        1. event_id: str
            - The id of the event. This is used to identify the event.
        2. event: str | List[str]
            - The name of the event. This is used to call the event.
            - If the event is a single string it gets converted to a list containing this string.
        3. conditions: List[:class:`Condition`]
            - A list of conditions that need to be fulfilled for the event to be available.
        4. priority: int
            - The priority of the event.
            - 1 = highest (the first 1 to occur is called blocking all other events)
            - 2 = middle (all 2's are called after each other)
            - 3 = lowest (selected random among 3's)
        5. event_type: str
            - The type of the event. This is used to identify the event type.

        ### Methods:
        1. :func:`check_event()`
            - Checks if the event is created correctly.
        2. :func:`check_options(**kwargs) -> bool`
            - Checks if all options are available.
        3. :func:`is_highlighted(**kwargs) -> bool`
            - Checks if the event is highlighted.
        4. :func:`get_thumbnail() -> str`
            - Returns the thumbnail of the event.
        5. :func:`get_form() -> str`
            - Returns the form of the event.
        6. :func:`get_id() -> str`
            - Returns the id of the event.
        7. :func:`get_location() -> str`
            - Returns the location of the event.
        8. :func:`set_location(location: str)`
            - Sets the location of the event.
        9. :func:`set_event_type(event_type: str)`
            - Sets the event type of the event.
        10. :func:`add_event(*event: :class:`Event`)`
            - Adds an event to the event.
        11. :func:`get_event() -> List[str]`
            - Returns the events depending on the priority.
        12. :func:`get_event_count() -> int`
            - Returns the number of events stored.
        13. :func:`get_select_type() -> int`
            - Returns the select type of the event.
        14. :func:`is_available(**kwargs) -> bool`
            - Returns True if all conditions are fulfilled.
        15. :func:`call(**kwargs)`
            - Calls the event.
        """

        def __init__(self, select_type: int, event: str, *options: Condition | Selector | Option | Pattern, thumbnail: str = "", register_self = True, override_location = None, title: str = None, label: str = None):
            self.event_id = str(event)
            self.event = event
            # the scene label; the key by default, a mod can point a key at its own scene
            self.label = str(label) if label else str(event)
            self.thumbnail = thumbnail
            self.title = title

            self.replay_category = "Misc"

            self.conditions_storage = ConditionStorage()
            self.values = SelectorSet()
            self.options = OptionSet()
            self.patterns = {}
            self.priority = 1
            self.force_highlight = False
            self.debuff_value = -1.0
            
            has_flag_condition = False
            for value in options:
                if isinstance(value, Condition):
                    if isinstance(value, LevelCondition):
                        max_level = get_highest_value(value.value)
                        if max_level not in event_register_by_max_level:
                            event_register_by_max_level[max_level] = []
                        event_register_by_max_level[max_level].append(event)
                    self.conditions_storage.add_condition(value)
                elif isinstance(value, Selector):
                    self.values.add_selector(value)
                elif isinstance(value, Option):
                    if isinstance(value, ForceHighlightOption):
                        self.force_highlight = True
                    elif isinstance(value, PriorityOption):
                        self.priority = value.priority
                    elif isinstance(value, ReplayCategoryOption):
                        self.replay_category = value.category
                    elif isinstance(value, EventSeenDebuffOption):
                        self.debuff_value = value.debuff
                    else:
                        self.options.add_option(value)
                elif isinstance(value, Pattern):
                    self.patterns[value.get_name()] = value

            

            if not self.conditions_storage.find_by_type("flag_condition") and (not hasattr(self, 'event_form') or self.event_form != "fragment"):
                # situation pool events follow the flag of their situation
                pool_conditions = self.conditions_storage.find_by_type("situation_pool")
                if pool_conditions:
                    self.conditions_storage.add_condition(SituationFlagCondition(pool_conditions[0].situation_key))
                else:
                    self.conditions_storage.add_condition(FlagCondition(None))

            rerollSelectors.append(self.values)

            # 1 = highest (the first 1 to occur is called blocking all other events)
            # 2 = middle (all 2's are called after each other)
            # 3 = lowest (selected random among 3's)
            self.select_type = select_type

            self.event_type = ""

            if register_self and is_mod_active(active_mod_key):
                event_register[self.event_id] = self
                event_label_register.setdefault(self.label, self)
            self.location = "misc"
            self.override_location = override_location
            if self.override_location != None:
                self.location = override_location

            if not hasattr(self, 'event_form'):
                self.event_form = "event"

            record_mod_content("event_fragment" if self.event_form == "fragment" else "event", self.event_id)

            self._invalid = False

        @property
        def conditions(self):
            if "conditions_storage" not in self.__dict__:
                self.conditions_storage = ConditionStorage(*self.__dict__.get("conditions", []))
            return self.conditions_storage.conditions

        def __str__(self):
            return self.event_id

        def __repr__(self):
            return self.event_id

        def _update(self, data: Dict[str, Any]):

            if not hasattr(self, 'event'):
                self.event = ""

            if not hasattr(self, 'event_id'):
                self.event_id = str(id(self))

            if not hasattr(self, 'conditions_storage'):
                self.conditions_storage = ConditionStorage(*self.__dict__.get('conditions', []))

            if not hasattr(self, 'priority'):
                self.priority = 1

            if not hasattr(self, 'select_type'):
                self.select_type = 3

            if not hasattr(self, 'label'):
                self.label = self.event

            if not hasattr(self, 'event_type'):
                self.event_type = ""

            if not hasattr(self, 'values'):
                self.values = []

            if not hasattr(self, 'event_form'):
                self.event_form = "event"

            if not hasattr(self, 'patterns'):
                self.patterns = {}

            if not hasattr(self, 'replay_category'):
                self.replay_category = "Misc"

            self.__dict__.update(data)

        def check_event(self):
            """
            Checks if the event is created correctly.
            If the event is not properly set up, an error message is printed. 
            It checks the following:
            301. If the priority is valid
            302. If all labels exist           
            """

            if self.select_type < 1 or self.select_type > 3:
                log("Event " + self.event_id + ": Select Type " + str(self.select_type) + " is not valid!", log_type="error", category="event")
                self._invalid = True

            # EventSelect has no label of its own; it runs through select_event_runner
            if not renpy.has_label(self.get_event_label()):
                log("Event " + self.event_id + ": Label " + self.get_event_label() + " is missing!", log_type="error", category="event")
                self._invalid = True

        def check_selectors(self):

            for selector in self.values.find_by_type("modifier"):
                keep_managed_modifier(self.event_id + ":" + selector.get_name())

        def check_options(self, **kwargs) -> bool:
            """
            Checks if all options are available.
            If an option is not available, it is removed from the event.
            """

            return self.options.check_options(**kwargs)

        def is_highlighted(self, **kwargs) -> bool:
            return self.is_available(**kwargs) and (self.select_type != 3 or self.force_highlight) and self.check_options(Highlight = True, parent_event = self, **kwargs)

        #############################
        # Attribute getter and setter

        def get_thumbnail(self) -> str:
            """
            Returns the thumbnail of the event.

            ### Returns:
            1. str
                - The thumbnail of the event.
            """

            if self.thumbnail == "":
                return "journal/empty_image_wide.webp"

            return self.thumbnail

        def get_form(self) -> str:
            """
            Returns the form of the event.

            ### Returns:
            1. str
                - The form of the event.
            """

            return self.event_form

        def get_id(self) -> str:
            """
            Returns the id of the event.

            ### Returns:
            1. str
                - The id of the event.
            """

            return self.event

        def get_title(self, *name_keys: str, quiet: bool = False) -> str:
            """
            Returns the name shown for the event.

            Names-file entries win over `title`, so a mod's names file can rename
            a base event without touching its definition.

            ### Parameters:
            1. *name_keys: str
                - Names-file keys to try first, most specific first.
                - Defaults to the event id.
            2. quiet: bool (Default False)
                - Don't log a missing name.
                - For lists of every event, where most having no name is expected.

            ### Returns:
            1. str
                - The first names-file entry found, else `title`, else the event id.
            """

            keys = name_keys or (self.event_id,)
            # A scene a mod swapped in under this key (label=): its own name comes
            # first, from the names file by label, then its title; only then the
            # key's entry, which names the original scene.
            label = getattr(self, 'label', self.event_id)
            if not name_keys and label != self.event_id:
                if label in translation_texts:
                    return translation_texts[label]
                if getattr(self, 'title', None):
                    return self.title
            for key in keys:
                if key in translation_texts:
                    return translation_texts[key]
            # getattr: events pickled before titles existed have no attribute
            title = getattr(self, 'title', None)
            if title:
                return title
            if not quiet:
                log_missing_name(" → ".join(keys))
            return self.event_id

        def get_location(self) -> str:
            """
            Returns the location of the event.

            ### Returns:
            1. str
                - The location of the event.
            """

            return self.location

        def set_location(self, location: str):
            """
            Sets the location of the event.

            ### Parameters:
            1. location: str
                - The location of the event.
            """

            self.location = location
            return

        def set_event_type(self, event_type: str):
            """
            Sets the event type of the event.
            DO NOT USE THIS METHOD DIRECTLY!
            This method is used by the EventStorage to set the event type to represent the source of the event.

            ### Parameters:
            1. event_type: str
                - The event type of the event.
            """

            self.event_type = event_type

        def set_pattern(self, name: str, pattern: Pattern):
            self.patterns[name] = pattern

        def get_pattern(self) -> Dict[str, Pattern]:
            return self.patterns

        def get_event(self) -> str:
            """
            Returns the events depending on the priority.
            If the priority is 1 a list containing the first event is returned.
            If the priority is 2 a list containing all events is returned.
            If the priority is 3 a list containing a random event is returned.

            ### Returns:
            1. List[str]
                - A list containing the events depending on the priority.
            """

            return self.event

        def get_event_label(self) -> str:
            return self.label

        def get_gallery_name(self) -> str:
            """
            The name the gallery files this event under: its label, so a scene a
            mod swapped in gets an entry of its own (its values needn't fit the
            original's). Equal to the key for every event without ``label=``.
            """

            return self.label

        def get_select_type(self) -> int:
            """
            Returns the select type of the event.

            ### Returns:
            1. int
                - The select type of the event.
            """

            return self.select_type

        def get_priority(self) -> int:
            """
            Returns the priority of the event.

            ### Returns:
            1. int
                - The priority of the event.
            """

            return self.priority

        def get_name(self) -> str:
            """
            Returns the name of the event.

            ### Returns:
            1. str
                - The name of the event.
            """

            return self.event

        #############################

        ###############
        # Event handler

        def is_available(self, **kwargs) -> bool:
            """
            Checks if the event is available.
            If all conditions are fulfilled, True is returned.

            ### Parameters:
            1. **kwargs
                - The arguments that are passed to the conditions.

            ### Returns:
            1. bool
                - True if all conditions are fulfilled.
                - False if at least one condition is not fulfilled.
            """

            if self._invalid:
                return False

            kwargs["event_name"] = self.get_name()
            
            if "values" not in kwargs.keys():
                kwargs["values"] = {}

            kwargs["values"].update(self.values.get_values())

            for condition in self.conditions:
                if not condition.is_fulfilled(**kwargs):
                    return False
            return True

        def get_kinks(self, **kwargs) -> List[str]:
            """
            The kink keys of this event's KinkConditions, without duplicates.

            ### Returns:
            1. List[str]
                - The kink keys, in the order they were attached.
            """

            output = []
            for condition in self.conditions_storage.find_by_type("kink_condition"):
                for key in condition.get_kinks():
                    if key not in output:
                        output.append(key)
            return output

        def kinks_allow(self, **kwargs) -> bool:
            """
            Whether the player's kink answers let this event run. Only the
            kinks are checked, not the other conditions, so it can be asked
            right after the prompt without re-rolling anything.
            """

            return all(get_kink_state(key) is not False for key in self.get_kinks())

        ###############

        ##############
        # Event caller

        def call(self, **kwargs):
            """
            Calls the event.

            ### Parameters:
            1. **kwargs
                - The arguments that are passed to the event.
            """

            # every way of starting an event ends up here (storages, effects,
            # situations), so open kinks are asked about here at the latest;
            # a "no" means the event simply doesn't run
            if not settle_event_kinks(self, **kwargs):
                return

            events = self.get_event_label()
            if "event_type" not in kwargs.keys():
                kwargs["event_type"] = self.event_type

            kwargs["event_form"] = self.event_form

            if "values" not in kwargs.keys():
                kwargs["values"] = {}



            if self.values != None:
                kwargs["values"].update(self.values.get_values())
                self.values.roll_values()

            kwargs["event_name"] = self.get_event()
            kwargs["gallery_name"] = self.get_gallery_name()
            kwargs["in_event"] = True
            kwargs["event_obj"] = self

            kwargs['image_patterns'] = self.patterns

            # Call the scene label directly. Going through call_event here nests a
            # second call_event (the parent event is already inside one) that shares
            # from_current="call_event_1" and re-enters the same scene forever.
            if isinstance(events, str):
                if renpy.has_label(events):
                    renpy.call(events, **kwargs)
            else:
                renpy.call("call_event", events, self.select_type, self.get_event(), **kwargs)

        ##############

    class EventComposite(Event):
        """
        Subclass of :class:`Event`.
        This class represents a composite event that is made up of multiple events.
        It takes a list of :class:`EventStorage` and calls them in order.

        ### Parameters:
        1. select_type: int
            - EVENT_BLOCKING, EVENT_ALWAYS or EVENT_RANDOM.
            - 1 = highest (the first 1 to occur is called blocking all other events)
            - 2 = middle (all 2's are called after each other)
            - 3 = lowest (selected random among 3's)
        2. event: str
            - The name of the event. This is used to call the event.
        3. fragments: List[:class:`EventStorage`]
            - The fragments that are part of the composite event.
        4. *conditions: :class:`Condition` | :class:`Selector` | :class:`Option` | :class:`Pattern`
            - The conditions that need to be fulfilled for the event to be available.
        5. thumbnail: str
            - The thumbnail of the event.
        """

        def __init__(self, select_type: int, event: str, fragments: List[FragmentStorage], *conditions: Condition | Selector | Option | Pattern, thumbnail: str = "", title: str = None, label: str = None):
            self.event_form = "composite"

            super().__init__(select_type, event, *conditions, thumbnail = thumbnail, title = title, label = label)

            self.fragments = [fragment for fragment in fragments if isinstance(fragment, FragmentStorage)]
            
            if self.values == None:
                self.has_fragment_reroll_option = []
            else:
                self.has_fragment_reroll_option = [selector for selector in self.values._selectors if selector.get_option_set().has_option("FragmentReroll")]


        def _update(self, data: Dict[str, Any]):
            self.event_form = "composite"

            super()._update(data)

            if not hasattr(self, 'fragments'):
                self.fragments = []

        def check_event(self):
            """
            Checks if the event is created correctly.
            If the event is not properly set up, an error message is printed.
            It checks the following:
            301. If the priority is valid
            302. If all labels exist
            303. If there are fragments added
            304. If the fragments are EventStorages
            """

            super().check_event()

            if len(self.fragments) == 0:
                log("Composite Event " + self.event_id + ": No fragments are added!", log_type="error", category="event")

            if any(not isinstance(fragment, EventStorage) for fragment in self.fragments):
                log("Composite Event " + self.event_id + ": Fragments have to be EventStorages!", log_type="error", category="event")

        def _fragment_check_kwargs(self, **kwargs) -> Dict[str, Any]:
            # roughly what select_fragments hands the fragments: the
            # composite's rolled values, its event type, fragment form
            kwargs = dict(kwargs)
            kwargs["values"] = dict(kwargs.get("values", {}))
            if self.values is not None:
                kwargs["values"].update(self.values.get_values())
            kwargs.setdefault("event_type", self.event_type)
            kwargs["event_form"] = "fragment"
            return kwargs

        def _has_fragment_kinks(self) -> bool:
            return any(event.get_kinks() for fragment in self.fragments for event in fragment.get_events())

        def is_available(self, **kwargs) -> bool:
            """
            Like :meth:`Event.is_available`, plus: when kinks leave a fragment
            storage without a single event, the composite can't run and is
            unavailable. A storage that is empty for other reasons keeps the
            old behaviour (an error in the log when the composite runs), so
            composites without kinked fragments behave exactly as before.
            """

            if not super().is_available(**kwargs):
                return False
            if get_kwargs('ignore_kinks', False, **kwargs):
                return True
            return self._fragments_allow_kinks(**kwargs)

        def _fragments_allow_kinks(self, **kwargs) -> bool:
            if not self._has_fragment_kinks():
                return True
            check_kwargs = self._fragment_check_kwargs(**kwargs)
            for fragment in self.fragments:
                if fragment.has_available_events(ignore_kinks = True, **check_kwargs) and not fragment.has_available_events(**check_kwargs):
                    return False
            return True

        def kinks_allow(self, **kwargs) -> bool:
            return super().kinks_allow(**kwargs) and self._fragments_allow_kinks(**kwargs)

        def get_kinks(self, **kwargs) -> List[str]:
            """
            The composite's own kinks plus those of every fragment that could
            be rolled, so a single prompt before the composite settles all of
            them and no fragment comes up later with an open kink.
            """

            output = super().get_kinks(**kwargs)
            check_kwargs = self._fragment_check_kwargs(**kwargs)
            check_kwargs["ignore_kinks"] = True
            for fragment in self.fragments:
                for event in fragment.get_events():
                    if not event.is_available(**check_kwargs):
                        continue
                    for key in event.get_kinks():
                        if key not in output:
                            output.append(key)
            return output

        def get_event(self) -> str:
            """
            Returns the event.

            ### Returns:
            1. str
                - The event.
            """

            return self.event

        def get_event_label(self) -> str:
            """
            Returns the event label.
            """

            return self.label

        def get_length(self) -> int:
            """
            Returns the number of fragments.

            ### Returns:
            1. int
                - The number of fragments.
            """

            return len(self.fragments)

        def get_fragment_storages(self):
            """
            Returns the fragments.

            ### Returns:
            1. List[:class:`EventStorage`]
                - The fragments.
            """

            return self.fragments

        def call_fragment(self, events: Event = None, **kwargs):
            """
            Calls a fragment.
            It selects the :class:`EventStorage` at the index and gets one random event that fulfills the conditions from it.

            ### Parameters:
            1. **kwargs
                - The arguments that are passed to the event.
            """

            # if events == None and index >= len(self.fragments):
            #     log("Composite Event " + self.event_id + ": Index (" + str(index) + ") out of range!", log_type="error", category="event")
            #     return

            # if events == None:
            #     events = self.fragments[index].get_one_possible_event(**kwargs)
            # if events == None:
            #     log("Composite Event " + self.event_id + ": No events available in fragment at index " + str(index) + "!", log_type="error", category="event")
            #     return

            if "event_type" not in kwargs.keys():
                kwargs["event_type"] = self.event_type

            kwargs["event_form"] = "fragment"

            if "values" not in kwargs.keys():
                kwargs["values"] = {}

            for selector in self.has_fragment_reroll_option:
                if not selector._realtime:
                    selector.update(**kwargs)

            if events.values != None:
                kwargs["values"].update(events.values.get_values())
                events.values.roll_values()

            kwargs["event_name"] = events.get_event()
            kwargs["gallery_name"] = events.get_gallery_name()
            kwargs["in_event"] = True

            event_obj = events

            kwargs["event_obj"] = event_obj

            kwargs['frag_image_patterns'] = event_obj.get_pattern()

            # kwargs["frag_index"] = index
            kwargs["frag_parent"] = self
            kwargs["is_fragment"] = True

            if is_replay(**kwargs):
                kwargs['decision_data'] = persistent.gallery['fragment'][events.get_gallery_name()]['decisions']
                last_data = get_last_data('fragment', events.get_gallery_name())
                data_keys = list(last_data.keys())
                j = 0

                if "values" not in kwargs.keys():
                    kwargs["values"] = {}

                while j < len(data_keys):
                    data_key = data_keys[j]
                    kwargs["values"][data_key] = last_data[data_key]
                    j += 1
    
            renpy.call("call_event", events.get_event_label(), self.select_type, events.get_event(), **kwargs)

        def select_fragments(self, **kwargs) -> List[Event]:
            """
            Selects all fragments that are available.
            It selects all fragments that have at least one event that fulfills the conditions.

            ### Parameters:
            1. **kwargs
                - The arguments that are passed to the conditions.

            ### Returns:
            1. List[:class:`Event`]
                - A list of all fragments that are available.
            """

            output = []

            for i in range(len(self.fragments)):
                repeatable = self.fragments[i].repeat_repeatable
                repeat_count = self.fragments[i].repeat_amount
                kwargs["repeatable"] = repeatable

                count = 0
                for j in range(repeat_count):
                    kwargs["used_events_repeatable"] = output
                    # priority 0 = all select types; True was wrongly passed as priority
                    # (True == 1), which skipped type-2/3 fragments such as PTA votes.
                    selected_event = self.fragments[i].get_one_possible_event(0, True, **kwargs)

                    if selected_event != None:
                        output.append(selected_event)
                        count += 1

                if count == 0:
                    log("Composite Event " + self.event_id + ": Not all events could be selected in fragment at index " + str(i) + "!", log_type="error", category="event")

            return output

    class EventSelect(Event):
        def __init__(self, select_type: int, event: str, text: str, event_list: Dict[str, EventStorage], *conditions: Condition | Selector | Option, thumbnail: str = "", override_menu_exit: str = "map_entry", fallback: str = None, person: Person = None, title: str = None):
            self.event_form = "select"

            super().__init__(select_type, event, *conditions, thumbnail = thumbnail, title = title)

            self.text = text
            self.event_list = event_list
            self.override_menu_exit = override_menu_exit
            self.fallback = fallback or default_fallback
            self.person = person or character.subtitles
            self.set_location("select")
            
        def _update(self, data: Dict[str, Any]):
            self.event_form = "select"

            super()._update(data)


        def is_available(self, **kwargs) -> bool:
            """
            Checks if the event is available.
            If all conditions are fulfilled, True is returned.

            ### Parameters:
            1. **kwargs
                - The arguments that are passed to the conditions.

            ### Returns:
            1. bool
                - True if all conditions are fulfilled.
                - False if at least one condition is not fulfilled.
            """

            if self._invalid:
                return False

            if not super().is_available(**kwargs):
                return False
            
            for storage in self.event_list.values():
                if storage.has_available_events(**kwargs):
                    return True

            return False

        def get_event_label(self) -> str:
            return 'select_event_runner'
        
        def is_highlighted(self, **kwargs) -> bool:
            return self.is_available(**kwargs) and any(e.has_available_highlight_events() for e in self.event_list.values())
        
        def call(self, **kwargs):
            kwargs["select_text"] = self.text
            kwargs["select_event_list"] = self.event_list
            kwargs["select_override_menu_exit"] = self.override_menu_exit
            kwargs["select_fallback"] = self.fallback
            kwargs["select_person"] = self.person
            super().call(**kwargs)

    class EventFragment(Event):
        def __init__(self, select_type: int, event: str, *conditions: Condition | Selector | Option, thumbnail: str = "", title: str = None, label: str = None):
            self.event_form = "fragment"

            super().__init__(select_type, event, *conditions, thumbnail = thumbnail, title = title, label = label)

            self.set_location("fragment")

    # endregion
    ########################

    def get_highest_priority_events(*events: Event) -> List[Event]:
        curr_priority = 1
        output = []
        for event in events:
            if event.get_priority() == curr_priority:
                output.append(event)
            elif event.get_priority() > curr_priority:
                curr_priority = event.get_priority()
                output = [event]

        return output

    def get_highest_priority_available_events(*events: Event, **kwargs) -> List[Event]:
        curr_priority = 1
        output = []
        for event in events:
            if event.is_available(**kwargs):
                if event.get_priority() == curr_priority:
                    output.append(event)
                elif event.get_priority() > curr_priority:
                    curr_priority = event.get_priority()
                    output = [event]

        return output

    ##############################
    # region Event label handler #
    ##############################

    def get_event_menu_title(location: str, option: str) -> str:
        """
        Returns the title of the event menu.

        ### Parameters:
        1. location: str
            - The location of the event.
        2. option: str
            - The option of the event.

        ### Returns:
        1. str
            - The title of the event menu.
        """

        return get_first_translation(f"event_{location}_{option}", f"event_{option}", option)

    def get_event_title(event_id: str, location: str = None) -> str:
        """
        Returns the name shown for an event, by id.

        ### Parameters:
        1. event_id: str
            - The id of the event.
        2. location: str (Default None)
            - If set, `event_{location}_{id}` and `event_{id}` are tried first.
            - Same keys as :func:`get_event_menu_title`.

        ### Returns:
        1. str
            - See :func:`Event.get_title`.
            - Ids that aren't registered events only go through the names files.
        """

        keys = (f"event_{location}_{event_id}", f"event_{event_id}", event_id) if location else (event_id,)
        event = event_register.get(event_id)
        if event is None:
            return get_first_translation(*keys)
        return event.get_title(*keys)

    def add_storage(event_dict: Dict[str, EventStorage], event_storage: EventStorage):
        """
        Adds an event storage to the event dictionary.

        ### Parameters:
        1. event_dict: Dict[str, :class:`EventStorage`]
            - The event dictionary that the event storage is added to.
        2. event_storage: :class:`EventStorage`
            - The event storage that is added to the event dictionary.
        """

        event_storage.mod_key = active_mod_key
        record_mod_content("pool", "{} / {}".format(event_storage.location, event_storage.get_name()))

        if not is_mod_active(active_mod_key):
            return

        register_highlighting(event_storage)

        event_dict[event_storage.get_name()] = event_storage

    # speaker names already reported, so a clash is logged once per session, not per event
    _speaker_bind_warned = set()

    def _warn_speaker_bind(name: str, message: str):
        if name in _speaker_bind_warned:
            return
        _speaker_bind_warned.add(name)
        log(message, log_type="error", category="dialogue")

    def bind_event_speakers():
        """
        Binds every registered Person under its speaker name (Person.get_speaker_name,
        `aona_komuro` -> `aona`) so a scene can write `aona "..."`, `aona.think "..."`
        or `aona.get_first_name()` without looking her up first. The persons come from
        person_storage, so a mod's persons are bound as soon as the mod is active.
        Called by begin_event; call it directly in labels that skip begin_event.

        A name that already holds anything other than a speaker (a Person, a Character
        or None, as left by older per-event bindings) is not overwritten: that would
        clobber game state like `time`. The clash is logged and the person stays
        reachable through Person["key"].
        """
        bound = {}
        for group in person_storage.values():
            for person in group.values():
                if not isinstance(person, Person):
                    continue
                name = person.get_speaker_name()
                if not name:
                    continue
                if not name.isidentifier() or keyword.iskeyword(name):
                    _warn_speaker_bind(name, "Person " + person.name + ": speaker name '" + name + "' is not a valid variable name; set speaker= on the Person.")
                    continue
                if name in bound:
                    if bound[name] is not person:
                        _warn_speaker_bind(name, "Persons " + bound[name].name + " and " + person.name + " share the speaker name '" + name + "'; " + bound[name].name + " keeps it. Set speaker= on one of them.")
                    continue
                current = getattr(renpy.store, name, None)
                if current is not None and not isinstance(current, (Person, ADVCharacter)):
                    _warn_speaker_bind(name, "Person " + person.name + ": speaker name '" + name + "' is already a store variable (" + type(current).__name__ + "); set speaker= on the Person.")
                    continue
                bound[name] = person
                setattr(renpy.store, name, person)

    def begin_event(version: str = "1", **kwargs):
        """
        This method is called at the start of an event after choices and topics have been chosen in the event.
        It hides leftover screens and, on a fresh scene (not a fragment or
        decision re-entry), clears the master layer so the map overview's
        ``map_image`` image does not sit over a paperdoll background.
        It prevents rollback to before this method and thus prevents changing choices and topics.
        It also starts the :class:`Gallery_Manager` if the event is not in replay which is used to track and register 
        the used variables and decisions in the event.

        ### Options:
            1. no_gallery = True
                - :class:`Gallery_Manager` will not be initiated and event will not be registered into the gallery
        """
        global seenEvents
        global gallery_manager

        bind_event_speakers()

        hide_all()

        # effects stop so nothing from the location bleeds into the scene; the
        # room tone stays under it, ducked
        renpy.sound.stop(fadeout = 1.0)
        # a voice left over from a scene that ended some unusual way; a scene
        # continuing in a fragment or decision starts its voices again itself
        stop_voice(fadeout = 0.5)

        event_name = get_kwargs("event_name", "", **kwargs)
        in_replay = get_kwargs("in_replay", False, **kwargs)
        no_gallery = get_kwargs("no_gallery", False, **kwargs)
        is_fragment = get_kwargs("is_fragment", False, **kwargs)
        is_decision_call = get_kwargs("is_decision_call", False, **kwargs)

        # the journal is silent, so a replay starts its location's sound itself
        if in_replay and not is_fragment and not is_decision_call and is_event_registered(event_name):
            play_location_ambience("building", get_event_from_register(event_name).get_location(), ducked = True)
        duck_ambience()
        start_event_music(**kwargs)

        # Map overview shows the map as `map_image` (an image, not a screen). hide_all()
        # only drops screens, so the map would stay at default zorder and cover a
        # paperdoll background (zorder -100). Skip on fragment/decision re-entry
        # so a continuing scene is not wiped.
        if not is_decision_call and not is_fragment:
            renpy.scene()
            renpy.hide("map_image")

        if in_replay:
            event = get_gallery_name_from_kwargs(**kwargs)
            event_form = get_kwargs('event_form', 'event', **kwargs)
            location = get_kwargs('location', 'misc', **kwargs)
            gallery_event = get_gallery_event(event)
            if gallery_event is not None:
                location = gallery_event.get_location()

            if not is_decision_call:
                if 'version' not in persistent.gallery[location][event]['options'].keys():
                    persistent.gallery[location][event]['options']['version'] = "1"
                
                if version != persistent.gallery[location][event]['options']['version']:
                    reset_gallery(location, event)
                    
                    if location not in persistent.gallery.keys():
                        location = ""

                    renpy.call("failed_replay_invalid_gallery", location)

        if not is_decision_call:
            gallery_manager = None
            if event_name != "" and not in_replay and not no_gallery:
                gallery_manager = Gallery_Manager(version = version, **kwargs)

        if not in_replay:
            set_event_seen(event_name)

        if in_replay:
            char_obj = None

        if not is_fragment:
            renpy.block_rollback()

        init_paperdoll_manager()

        if event_name != "":
            renpy.call("show_sfw_text", event_name)

    def end_event(return_type: str = "new_daytime", **kwargs):
        """
        This method is called at the end of an event.
        It returns to the map overview or calls a new daytime event.
        In case of a replay, it returns to the journal.

        ### Parameters:
        1. return_type: str (Default "new_daytime")
            - The type of the return.
            - If return_type is "new_daytime", a new daytime event is called.
            - If return_type is "new_day", a new day event is called.
            - If return_type is "none", nothing is called.
        """

        global is_in_replay

        frags = get_kwargs("frag_order", [], **kwargs)
        frag_index = get_kwargs("frag_index", 0, **kwargs)
        frag_parent = get_kwargs("frag_parent", None, **kwargs)

        unload_paperdoll_manager()

        # every way out of a scene (next fragment, replay, cheat menu, map)
        # passes here, so no voice outlives its scene
        stop_voice()

        if len(frags) > 0 and frag_index + 1 < len(frags):
            kwargs["frag_index"] = frag_index + 1
            if frag_parent != None:
                frag_parent.call_fragment(frags[frag_index + 1], **kwargs)

        is_in_replay = False

        if situation_manager is not None:
            situation_manager.clear_progress_blocks()

        in_replay = get_kwargs("in_replay", False, **kwargs)
        if in_replay:
            is_in_replay = False
            stop_ambience()
            stop_music()
            display_journal = get_kwargs("journal_display", "", **kwargs)
            renpy.call("open_journal", 7, display_journal, from_current = False)
            return

        # Event was started from the cheat menu: return to the events cheat page
        # instead of advancing the game (skips daytime progression and threshold checks).
        cheat_event_return = get_kwargs("cheat_event_return", False, **kwargs)
        if cheat_event_return:
            restore_location_ambience()
            renpy.call("open_journal", 5, "events", from_current = False)
            return

        situation_manager.check_all_thresholds(**kwargs)
        situation_manager.check_passives(**kwargs)
        situation_manager.check_teasers(**kwargs)
        situation_manager.check_resolutions(**kwargs)

        renpy.sound.stop(fadeout = 1.0)
        # re-resolved, so a level or flag the scene changed is heard right away
        restore_location_ambience()

        # Situation events queued above (or during the event) run first; the
        # drain label then continues with the routing below.
        if situation_manager.has_pending_events():
            renpy.call("drain_situation_events", return_type, **kwargs)

        route_end_event(return_type, **kwargs)

    def route_end_event(return_type: str = "new_daytime", **kwargs):
        """
        Final routing step of end_event.

        ### Parameters:
        1. return_type: str (Default "new_daytime")
            - "new_daytime", "new_day", "none", "custom" or anything else (map_entry).
        """
        if return_type == END_NEW_DAYTIME:
            renpy.jump("new_daytime")
        elif return_type == END_NEW_DAY:
            renpy.jump("new_day")
        elif return_type == END_NONE:
            return
        elif return_type == END_CUSTOM:
            renpy.call(get_value_ng('return_label', 'map_entry', **kwargs))
        else:
            # a typo here used to fall through silently and skip the daytime advance
            if return_type != END_MAP:
                log("end_event: unknown return_type '" + str(return_type) + "', falling back to map_entry", log_type="error", category="event")
            renpy.jump("map_entry")

    def check_registered_events():
        """
        Validates every registered event (select type, label) and hides the broken
        ones. Reads event_register, so a mod's events and new buildings are covered
        without being listed anywhere.
        """
        for event in event_register.values():
            event.check_event()

    def is_event_registered(name: str) -> bool:
        """
        Checks if an event is registered.

        ### Parameters:
        1. name: str
            - The name of the event

        ### Returns:
        1. bool
            - True if the event is registered.
            - False if the event is not registered.
        """

        return name in event_register.keys()

    def get_event_from_register(name: str) -> Event:
        """
        Gets an event from the event register

        ### Parameters:
        1. name: str
            - The name of the event

        ### Returns:
        1. :class:`Event`
            - The event
            - If the event does not exist None is returned
        """

        if name in event_register.keys():
            return event_register[name]
        return None

    ##############################
    # region Mod replacement

    def replace_event(key: str, event: Event):
        """
        Puts ``event`` in place of the registered event ``key``, in every
        storage that holds it and in the event register. Done once at load
        time (init 1 or later, after set_current_mod); nothing happens while
        the mod is off. The new event must carry the same key, which keeps
        "seen", progress and every story chain that waits on the key intact.
        It replaces everything (conditions, images, priority, label); offering
        alternatives, e.g. without a kink, is up to the mod.

        ### Parameters:
        1. key: str
            - The key of the event to replace.
        2. event: :class:`Event`
            - The replacement, created with the same key (use ``label=`` to
                play a scene of your own).
        """

        if not is_mod_active(active_mod_key):
            return
        if event.get_id() != key:
            log(f"replace_event: the replacement for '{key}' has the key '{event.get_id()}'; it must use the same key", log_type = "error", category = "event")
            return

        original = event_register.get(key)
        if original is None:
            log(f"replace_event: no event '{key}' to replace", log_type = "warning", category = "event")

        found = False
        for storage in event_storage_register:
            for events in storage.events.values():
                if key not in events:
                    continue
                old = events.pop(key)
                storage.events[event.get_select_type()][key] = event
                storage.register_event_for_location(event, storage.location)
                for location_events in location_event_register.values():
                    location_events.discard(old)
                found = True
                break

        if original is not None and not found:
            log(f"replace_event: '{key}' is in no storage; only the register entry was replaced", log_type = "warning", category = "event")

        event_register[key] = event
        event_label_register.setdefault(event.get_event_label(), event)
        register_event_replay_category(event)

    def set_event_label(key: str, label: str, title: str = None):
        """
        Lets the registered event ``key`` play the scene ``label`` instead,
        keeping its conditions, images and priority. Works on a copy, so the
        original (and its gallery entry) stays as it was.

        ### Parameters:
        1. key: str
            - The event to point elsewhere.
        2. label: str
            - The scene to play.
        3. title: str (Default None)
            - The name of the new scene, e.g. for its gallery entry. A names-file
                entry for ``label`` wins over it; without either, the original's
                title is kept.
        """

        if not is_mod_active(active_mod_key):
            return
        original = event_register.get(key)
        if original is None:
            log(f"set_event_label: no event '{key}'", log_type = "warning", category = "event")
            return

        import copy
        relabeled = copy.copy(original)
        relabeled.label = str(label)
        if title:
            relabeled.title = title
        record_mod_change("event", key)
        replace_event(key, relabeled)

    def add_event_conditions(key: str, *conditions: Condition):
        """
        Adds conditions to the registered event ``key`` (load time, mod-gated).
        Only conditions: selectors, options and patterns are not taken here.
        """

        if not is_mod_active(active_mod_key):
            return
        event = event_register.get(key)
        if event is None:
            log(f"add_event_conditions: no event '{key}'", log_type = "warning", category = "event")
            return

        for condition in conditions:
            if not isinstance(condition, Condition):
                log(f"add_event_conditions('{key}'): {condition!r} is not a Condition, skipped", log_type = "error", category = "event")
                continue
            event.conditions_storage.add_condition(condition)
        record_mod_change("event_conditions", key)

    # endregion
    ##############################

    def get_fragment_storage_from_register(id: str) -> EventStorage:
        """
        Gets an event storage from the event register

        ### Parameters:
        1. id: str
            - The id of the event storage

        ### Returns:
        1. :class:`EventStorage`
            - The event storage
            - If the event storage does not exist None is returned
        """

        if id in fragment_storage_register.keys():
            return fragment_storage_register[id]
        return None

    # endregion
    ##############################

#######################
# region Event caller #
#######################

label call_available_event(event_storage, select_type = 0, no_fallback = False, **kwargs):
    # """
    # Calls the available events of a storage, picked by select type.

    # ### Parameters:
    # 1. event_storage: :class:`EventStorage`
    #     - The event storage that is used to call the events.
    # 2. select_type: int (Default 0)
    #     - The select type to pick from (EVENT_BLOCKING / EVENT_ALWAYS / EVENT_RANDOM).
    #     - 0 goes through all select types, blocking first.
    # 3. **kwargs
    #     - The arguments that are passed to the events.
    # """

    $ events_list = []
    # events the player turned down in the kink prompt during this call
    $ declined_events = []

    if no_fallback:
        $ events_list = event_storage.get_available_events(select_type, True, **kwargs)
    else:
        $ events_list = event_storage.get_available_events_with_fallback(select_type, True, **kwargs)

    $ i = 0
    while(len(events_list) > i):
        $ event_obj = events_list[i]

        # Ask about open kinks before the event runs.
        if not settle_event_kinks(event_obj, **kwargs):
            # skipped; the rest of an EVENT_ALWAYS group still runs
            $ declined_events.append(event_obj.get_id())
        else:
            # Dispatch through Event.call() so subclasses (EventSelect) can inject
            # their extra kwargs. Calling get_event_label() here skipped that.
            $ event_obj.call(**kwargs)
        $ i += 1

        # Every event of this pick was turned down (a single EVENT_BLOCKING or
        # EVENT_RANDOM pick, or a whole EVENT_ALWAYS group): pick again without
        # them. With select type 0 that falls through 1 → 2 → 3 like the first pick did.
        if i >= len(events_list) and all(event.get_id() in declined_events for event in events_list):
            $ events_list = event_storage.get_available_events(select_type, True, exclude = declined_events, **kwargs)
            $ i = 0
            if len(events_list) == 0:
                $ route_kink_declined(event_storage, no_fallback, **kwargs)

    return

label call_event(event_obj_var, select_type = 0, event_obj_name = "", **kwargs):
    # """
    # Calls an event, a label, a list of labels or the available events of a storage.

    # ### Parameters:
    # 1. event_obj: str | List[str] | :class:`Event` | :class:`EventStorage`
    #     - The event that is called.
    #     - If the event is a string, the event is called.
    #     - If the event is a list of strings, all events in the list are called.
    #     - If the event is an :class:`Event`, the event is called.
    #     - If the event is an :class:`EventStorage`, all events in the :class:`EventStorage` are called.
    # """

    if isinstance(event_obj_var, EventStorage):
        call call_available_event(event_obj_var, select_type, **kwargs) from _call_call_available_event_1
    if isinstance(event_obj_var, Event):
        $ event_obj_var.call(**kwargs)
    if isinstance(event_obj_var, str):
        if renpy.has_label(event_obj_var):
            $ gallery_manager = None
            if event_obj_name == "":
                $ event_obj_name = event_obj_var
            $ kwargs["event_name"] = event_obj_name
            # the caller (Event.call, call_fragment, a replay) knows the gallery name
            $ kwargs.setdefault("gallery_name", event_obj_name)
            $ kwargs["in_event"] = True
            $ renpy.call(event_obj_var, from_current="call_event_1", **kwargs)
    if isinstance(event_obj_var, list):
        $ i = 0
        while(len(event_obj_var) > i):
            if renpy.has_label(event_obj_var[i]):
                $ gallery_manager = None
                if event_obj_name == "":
                    $ event_obj_name = event_obj_var[i]
                $ kwargs["event_name"] = event_obj_name
                $ kwargs.setdefault("gallery_name", event_obj_name)
                $ kwargs["in_event"] = True
                $ renpy.call(event_obj_var[i], from_current="call_event_2", **kwargs)
            $ i += 1

    return

# endregion
#######################

################################
# region Default event handler #
################################

label default_fallback_event (**kwargs):

    $ local_subtitles = Character(
        None,
        window_background = None,
        what_color = "#f4ead6",
        what_size = 33,
        what_outlines = [( 1, "#000000", 0, 0 )],
        what_xalign = 0.5,
        what_textalign = 0,
        what_layout = 'subtitle'
    )

    $ text = "There is nothing to do here."

    if "fallback_text" in kwargs.keys():
        $ text = kwargs["fallback_text"]

    $ local_subtitles(text)
    jump map_entry

label select_event_runner(**kwargs):

    $ text = get_kwargs('select_text', "What do you want to do?", **kwargs)
    $ event_list = get_kwargs('select_event_list', None, **kwargs)
    $ override_menu_exit = get_kwargs('select_override_menu_exit', 'map_entry', **kwargs)
    $ fallback = get_kwargs('select_fallback', default_fallback, **kwargs)
    $ person = get_kwargs('select_person', character.subtitles, **kwargs)

    if event_list is None:
        $ log("Select Event: No event list available!", log_type="error", category="event")
    elif len(event_list) != 0:
        call call_event_menu (
            text, 
            event_list,
            fallback,
            person,
            override_menu_exit = override_menu_exit,
            **kwargs
        ) from select_event_runner_1

    call expression override_menu_exit from select_event_runner_2

label composite_event_runner(**kwargs):

    $ event_obj = get_kwargs('event_obj', None, **kwargs)
    if event_obj == None:
        $ log("Composite Event: No event object available!", log_type="error", category="event")
        $ end_event(END_MAP, **kwargs)

    $ events = get_frag_list(**kwargs)

    if len(events) == 0:
        $ log("Composite Event " + event_obj.event_id + ": No events available in fragments!", log_type="error", category="event")
        $ end_event(END_MAP, **kwargs)

    $ kwargs["frag_order"] = events

    $ event_obj.call_fragment(events[0], **kwargs)
        
    $ end_event(END_MAP, **kwargs)

# endregion
################################

########################
# region Movie Sandbox #
########################

init -1 python:
    sandbox_after_event_check      = Event(EVENT_ALWAYS, "start_sandbox.after_check")
    sandbox_check_events = EventStorage("sandbox_check_events", "misc", fallback = sandbox_after_event_check)

label start_sandbox (**kwargs):
    # """
    # This label starts the sandbox movie mode
    #
    # ### Parameters:
    # 1. naughty_map: Dict[str, Dict[str, List[str]]]
    #     - A mapping that defines what actions can be performed in what locations and what clothing can be worn.
    #    - The first key is the location, the second key is the position, and the value is a list of clothing options.
    # 2. level: int
    #     - The level of the character during the act.
    # 3. file_preset: str
    #     - The preset for the file name. It should contain the following placeholders: <location>, <position>, <clothing>, <variant>.
    # 4. movie_preset: str
    #     - The preset for the movie name. It should contain the following placeholders: <location>, <position>, <clothing>, <variant>.
    # 5. character: Character
    #     - The character that is involved in the act.
    # 6. voice_person: Person (optional)
    #     - Who is heard in the sandbox; without it the sandbox stays silent.
    # 7. voice_map: Dict[str, Optional[Tuple[str, str]]] (optional)
    #     - position -> (kind, intensity) or None for silence; positions left
    #       out use SANDBOX_VOICE_DEFAULTS. "cum" plays her climax.
    # 8. kwargs: Dict[str, Any]
    #     - Additional keyword arguments.
    # """

    $ sandbox_data = kwargs

    call call_available_event(sandbox_check_events, **kwargs) from _call_call_available_event

label .after_check (**kwargs):

    $ kwargs = sandbox_data

    $ naughty_map = get_kwargs('naughty_map', **kwargs)
    $ cum_map = get_kwargs('cum_map', **kwargs)
    $ level = get_kwargs('level', **kwargs)

    $ kwargs['naughty_location'] = list(naughty_map.keys())[0]
    $ kwargs['naughty_position'] = list(naughty_map[get_kwargs('naughty_location', **kwargs)].keys())[0]
    $ kwargs['naughty_clothing'] = naughty_map[get_kwargs('naughty_location', **kwargs)][get_kwargs('naughty_position', **kwargs)][0]
    $ kwargs['is_cumming'] = False
    $ kwargs['naughty_variant'] = 0
    $ kwargs['no_gallery'] = True
    $ kwargs['override_menu_exit'] = None
    $ kwargs['override_menu_exit_with_kwargs'] = "start_sandbox.start"
    $ kwargs['naughty_level'] = level


    call .start( **kwargs) from _call_start_sandbox_start

label .start (**kwargs):

    $ location = get_kwargs('naughty_location', **kwargs)
    $ position = get_kwargs('naughty_position', **kwargs)
    $ clothing = get_kwargs('naughty_clothing', **kwargs)
    $ variant = get_kwargs('naughty_variant', **kwargs)
    $ is_cumming = get_kwargs('is_cumming', **kwargs)
    $ mapping = get_kwargs('naughty_map', **kwargs)
    $ cum_map = get_kwargs('cum_map', **kwargs)


    if position not in mapping[location]:
        $ position = list(mapping[location].keys())[0]

    if clothing not in mapping[location][position]:
        $ clothing = mapping[location][position][0]

    $ file_preset = get_kwargs('file_preset', **kwargs)
    if is_cumming:
        $ file_preset = file_preset.replace('.webm', '_cum.webm')

    $ file = file_preset.replace('<location>', location).replace('<position>', position).replace('<clothing>', clothing)
    $ max_variant = get_file_max_value('variant', file, 0, 100)
    
    if variant > max_variant:
        $ variant = 0

    $ movie_preset = get_kwargs('movie_preset', **kwargs)
    if is_cumming:
        $ movie_preset = movie_preset + "_cum_idle"

    $ movie = movie_preset.replace('<location>', location).replace('<position>', position).replace('<clothing>', clothing).replace('<variant>', str(variant))

    # voice_person is heard per position (voice_map, else SANDBOX_VOICE_DEFAULTS)
    $ voice_person = get_kwargs('voice_person', None, **kwargs)
    if voice_person is not None:
        $ sandbox_voice = sandbox_voice_for(position, get_kwargs('voice_map', None, **kwargs))
        if sandbox_voice is None:
            $ stop_voice(voice_person, fadeout = 0.5)
        else:
            $ start_voice(voice_person, *sandbox_voice)

    if is_cumming:
        if voice_person is not None:
            $ play_voice(voice_person, "climax")
        $ idle_movie = movie.replace('cum_idle', 'cum')
        $ idle_file = file.replace('cum', 'cum_idle').replace('<variant>', str(variant))
        $ hide_all()
        # $ renpy.movie_cutscene(idle_file, None, 0)
        scene expression idle_movie with dissolveM
        $ renpy.pause(cum_map[location][position][clothing])
        $ hide_all()

    # play movies
    scene expression movie with dissolveM
    

    $ icons = []

    if len(mapping.keys()) > 1:
        $ icons.append("location")

    if len(mapping[location].keys()) > 1:
        $ icons.append("position")

    if len(mapping[location][position]) > 1:
        $ icons.append("clothing")

    if max_variant > 0:
        $ icons.append("variant")

    if location in cum_map.keys() and position in cum_map[location].keys() and clothing in cum_map[location][position].keys() and not is_cumming:
        $ icons.append("cumming")

    if location in cum_map.keys() and position in cum_map[location].keys() and clothing in cum_map[location][position].keys() and is_cumming:
        $ icons.append("return")

    call screen naughty_scene_icons(*icons)
    if _return == "change_location":
        call .change_location (**kwargs) from _call_start_sandbox_change_location
    elif _return == "change_position":
        call .change_position (**kwargs) from _call_start_sandbox_change_position
    elif _return == "change_clothing":
        call .change_clothing (**kwargs) from _call_start_sandbox_change_clothing
    elif _return == "change_variant":
        call .change_variant (**kwargs) from _call_start_sandbox_change_variant
    elif _return == "cum":
        call .trigger_cum (**kwargs) from _call_start_sandbox_trigger_cum
    elif _return == "return":
        call .return_cum (**kwargs) from _call_start_sandbox_return_cum
    elif _return == "stop":
        $ end_event(END_NEW_DAYTIME, **kwargs)

label .change_location (**kwargs):
    $ elements = []

    $ kwargs['is_cumming'] = False

    python:
        for location in mapping.keys():
            elements.append(MenuElement(location, get_translation(location), ChangeKwargsEffect('naughty_location', location)))

    $ call_custom_menu_with_text("Where do you want to move to?", get_kwargs('character', character.subtitles, **kwargs), False, *elements, **kwargs)

label .change_position (**kwargs):
    $ location = get_kwargs('naughty_location', **kwargs)
    $ mapping = get_kwargs('naughty_map', **kwargs)

    $ kwargs['is_cumming'] = False

    $ elements = []
    python:
        for position in mapping[location].keys():
            elements.append(MenuElement(position, get_translation(position), ChangeKwargsEffect('naughty_position', position)))

    $ call_custom_menu_with_text("What do you want to do next?", get_kwargs('character', character.subtitles, **kwargs), False, *elements, **kwargs)

label .change_clothing (**kwargs):
    $ location = get_kwargs('naughty_location', **kwargs)
    $ position = get_kwargs('naughty_position', **kwargs)
    $ mapping = get_kwargs('naughty_map', **kwargs)

    $ kwargs['is_cumming'] = False

    $ elements = []
    python:
        for clothing in mapping[location][position]:
            # check if clothing string ends with "_[number]" and if yes extract the number
            if clothing[-1].isdigit():
                clothing_level = int(clothing.split('_')[-1])
                if level < clothing_level:
                    continue

            elements.append(MenuElement(clothing, get_translation(clothing), ChangeKwargsEffect('naughty_clothing', clothing)))

    $ call_custom_menu_with_text("What do you want me to wear?", get_kwargs('character', character.subtitles, **kwargs), False, *elements, **kwargs)

label .change_variant (**kwargs):
    $ location = get_kwargs('naughty_location', **kwargs)
    $ position = get_kwargs('naughty_position', **kwargs)
    $ clothing = get_kwargs('naughty_clothing', **kwargs)
    $ variant = get_kwargs('naughty_variant', **kwargs)

    $ kwargs['is_cumming'] = False

    $ file = get_kwargs('file_preset', **kwargs).replace('<location>', location).replace('<position>', position).replace('<clothing>', clothing)
    $ max_variant = get_file_max_value('variant', file, 0, 100)
    $ variant += 1
    if variant > max_variant:
        $ variant = 0
    $ kwargs['naughty_variant'] = variant
    call .start(**kwargs) from _call_start_sandbox_start_1

label .trigger_cum (**kwargs):
    $ location = get_kwargs('naughty_location', **kwargs)
    $ position = get_kwargs('naughty_position', **kwargs)
    $ clothing = get_kwargs('naughty_clothing', **kwargs)
    $ variant = get_kwargs('naughty_variant', **kwargs)
    $ kwargs["is_cumming"] = True

    $ file = get_kwargs('file_preset', **kwargs).replace('<location>', location).replace('<position>', position).replace('<clothing>', clothing).replace('.webm', '_cum.webm')
    $ max_variant = get_file_max_value('variant', file, 0, 100)
    if variant > max_variant:
        $ variant = max_variant
    call .start(**kwargs) from _call_start_sandbox_start_2

label .return_cum (**kwargs):
    $ location = get_kwargs('naughty_location', **kwargs)
    $ position = get_kwargs('naughty_position', **kwargs)
    $ clothing = get_kwargs('naughty_clothing', **kwargs)
    $ variant = get_kwargs('naughty_variant', **kwargs)
    $ kwargs["is_cumming"] = False

    $ file = get_kwargs('file_preset', **kwargs).replace('<location>', location).replace('<position>', position).replace('<clothing>', clothing)
    $ max_variant = get_file_max_value('variant', file, 0, 100)
    if variant > max_variant:
        $ variant = max_variant
    call .start(**kwargs) from _call_start_sandbox_start_3

# (icons entry, icon file, label, return value); "stop" is always there
define NAUGHTY_SCENE_BUTTONS = [
    ("clothing", "scene_clothing", "Outfit", "change_clothing"),
    ("position", "scene_position", "Position", "change_position"),
    ("location", "scene_location", "Location", "change_location"),
    ("variant", "scene_variant", "Variation", "change_variant"),
    ("cumming", "scene_finish", "Finish", "cum"),
    ("return", "scene_return", "Back", "return"),
    ("stop", "scene_stop", "Stop", "stop"),
]

# the scene's controls on a leather patch at the right edge, the same stitched
# leather and stamped icons as the quick menu, with their names written beside them
screen naughty_scene_icons(*icons):
    frame:
        style "quick_patch"
        yalign 0.42
        offset (-14, 0)

        vbox:
            spacing 4
            for entry, icon, label, value in NAUGHTY_SCENE_BUTTONS:
                if entry in icons or entry == "stop":
                    if entry == "stop":
                        add Solid("#f4ead640") xsize 150 ysize 1 xalign 1.0
                    button:
                        style "scene_control_button"
                        action Return(value)
                        hbox:
                            spacing 10
                            xalign 1.0
                            text label style "scene_control_text" yalign 0.5
                            fixed:
                                xysize (48, 48)
                                add "gui/journal/ui/quick_{}_idle.webp".format(icon)
                                add "gui/journal/ui/quick_{}_hover.webp".format(icon) at scene_control_hover

style scene_control_button is empty:
    xalign 1.0
    padding (8, 0, 0, 0)

style scene_control_text is default:
    font "fonts/CrimsonPro-SemiBold.ttf"
    size 23
    color "#ecdcbc"
    hover_color "#e4be70"

# the brass icon fades in over the cream one while the row is hovered
transform scene_control_hover:
    on idle:
        linear 0.12 alpha 0.0
    on hover:
        linear 0.12 alpha 1.0

# endregion
########################

label failed_replay_invalid_gallery (display_journal):
    dev "Sorry, it seems the event you want to replay has been reworked and the gallery in the data is not valid anymore."
    dev "The gallery data for this event will now be reset, so it will continue to work in the future."
    dev "Unfortunately you'll have to unlock the event and it's variants again."
    dev "I apologize for the inconvenience!"

    $ is_in_replay = False
    $ renpy.call("open_journal", 7, display_journal, from_current = False)