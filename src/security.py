__metaclass__ = type

class Security:
    """
    Base class for 
    """
    def __init__(self, tolerance):
        """
        tolerance: the tolerated difference in the foreseen commands
        """
        self.tolerance = tolerance

    def check_ok(self, past_comms, curr_comm):
        """
        it checks if the current command is tolerated according to the past
        commands

        past_comms: list of past commands
        curr_comm:  the current command

        return: bool
        """
        pass

    def correct(self, past_comms, curr_comm):
        """
        This method is invoked upon a False check_ok(). It reacts and
        corrects the current command to keep the tolerance according to
        the past commands.

        past_comms: list of past commands
        curr_comm:  the current command

        return: corrected command
        """
        pass



class ArmWatchDog(Security):
    """
    Base class for a robotic arm watch dog.
    The considered robotic arm is the Niryo One
    """
    def __init__(self, tolerance):
        """
        tolerance: list of six floats pairs with the tolerated
                   positive and negative radian difference in
                   each joint. [(positive_tolerance, negative_tolerance)...]
        """
        super().__init__(tolerance)

    def check_ok(self, past_comms, curr_comm):
        """
        It checks if the current command is tolerated according to the past
        commands. A command is a list of 6 floats expressing in radians the
        twist of each joint, e.g., [0.1, 0.2, 0.3, 0.4, 0.5, 0.6]
        Note, the tolerances are checked substracting curr-past

        past_comms: list of past commands. past_comms[0] is the most recent
        curr_comm:  the current command

        return: bool
        """
        return all([curr-past<=tol[0] if curr>=past else curr-past<=tol[1]\
                    for past, curr, tol\
                    in zip(past_comms[0], curr_comm, self.tolerance)])

    def correct(self, past_comms, curr_comm):
        """
        This method is invoked upon a False check_ok(). It reacts and
        corrects the current command to keep the tolerance according to
        the past commands.

        past_comms: list of past commands
        curr_comm:  the current command

        return: corrected command
        """
        diffs = [curr-past for past,curr in zip(past_comms[0], curr_comm)]

        return [past + min(diff, tol[0])\
                  if diff>=0 else\
                past + max(diff, tol[1])\
                for past,diff,tol in zip(past_comms[0], diffs, self.tolerance)]



