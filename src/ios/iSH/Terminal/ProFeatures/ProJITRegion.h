#import <Foundation/Foundation.h>
#import <stddef.h>

BOOL ProJITCreateRegion(size_t bytes, void **rxOut, void **rwOut);
BOOL ProJITCanExecute(void);
