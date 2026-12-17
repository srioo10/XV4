// On-disk file system format.
// Both the kernel and user programs use this header file.


#define ROOTINO 1  // root i-number
#define BSIZE 512  // block size

// ChronoFS Configuration
#define MAX_VERSIONS_PER_FILE 10    // the oldest version is dropped after this many
#define TRASH "/.deleted"           // deleted files that have versions wait here
#define TRASHINO 2                  // its i-number. Only unlink() puts things in it, and nobody removes it

// Disk layout:
// [ boot block | super block | log | inode blocks |
//   free bit map | data blocks]
//
// mkfs computes the super block and builds an initial file system. The
// super block describes the disk layout:
struct superblock {
  uint size;         // Size of file system image (blocks)
  uint nblocks;      // Number of data blocks
  uint ninodes;      // Number of inodes.
  uint nlog;         // Number of log blocks
  uint logstart;     // Block number of first log block
  uint inodestart;   // Block number of first inode block
  uint bmapstart;    // Block number of first free map block
};

#define NDIRECT 10
#define NINDIRECT (BSIZE / sizeof(uint))
#define MAXFILE (NDIRECT + NINDIRECT)

// On-disk inode structure
struct dinode {
  short type;           // File type
  short major;          // Major device number (T_DEV only)
  short minor;          // Minor device number (T_DEV only)
  short nlink;          // Number of links to inode in file system
  
  uint size;            // Size of file (bytes)
  uint addrs[10];   // Data block addresses
  uint indirect;
  //added these
  uint create_time;     // Creation timestamp
  uint version_head;
};

// Inodes per block.
#define IPB           (BSIZE / sizeof(struct dinode))

// Block containing inode i
#define IBLOCK(i, sb)     ((i) / IPB + sb.inodestart)

// Bitmap bits per block
#define BPB           (BSIZE*8)

// Block of free map containing bit for block b
#define BBLOCK(b, sb) (b/BPB + sb.bmapstart)

// Directory is a file containing a sequence of dirent structures.
#define DIRSIZ 14

struct dirent {
  ushort inum;
  char name[DIRSIZ];
};

// One saved version of a file. Fills one block and owns every block it points to.
struct version_node {
  uint timestamp;           // When this version was created
  uint prev_version;        // Block number of previous version (0 if first)
  uint addrs[NDIRECT];      // Copies of the file's data blocks, laid out like a dinode
  uint indirect;
  uint nblocks;             // Number of data blocks
  uint file_size;           // File size at this version
  char description[32];     // Optional description
};

// Version information (for user queries)
struct version_info {
  uint version_num;         // Version number (0 = newest)
  uint timestamp;           // When created
  uint file_size;           // File size at this version
  uint block_count;         // Number of blocks
  char description[32];     // Optional description
};
