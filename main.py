#!/usr/bin/env python3
import multiprocessing
from vidfetch.app import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
